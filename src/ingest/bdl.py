"""GUS Bank Danych Lokalnych (BDL) API → population and other unit-level variables.

Verified against the live API and its Swagger (bdl.stat.gov.pl/api/v1/swagger/doc/swagger.json), 2026-12-08:
* GET /data/by-unit/{unit-id}?var-id=..&year=..&format=json  → results[].values[] = {year, val, attrId}
* GET /units/search?name=..&level=6                          → unit ids (level 6 = gmina)
* GET /variables/{id}                                          → variable metadata
* anonymous use is allowed; optional key in header X-ClientId (GUS_BDL_API_KEY in .env)

Default variable: 72305 — "Ludność wg grup wieku i płci" (subject P2137), age "ogółem", sex "ogółem", persons.

    python -m src.ingest.bdl --snapshot 2026-12-08 --areas szczecin poznan gdansk --years 2023 2024 2025

Raw JSON responses go to data/raw/bdl_<snapshot>/ (immutable); a tidy table to
data/interim/bdl_population_<snapshot>.parquet.
"""
from __future__ import annotations

import argparse
import json
import logging
from typing import Sequence

import pandas as pd

from src import config
from src.ingest.http_client import PoliteClient

log = logging.getLogger("bdl")

POPULATION_TOTAL = "72305"


def client(snapshot: str) -> PoliteClient:
    headers = {"Accept": "application/json"}
    if config.GUS_BDL_API_KEY:
        headers["X-ClientId"] = config.GUS_BDL_API_KEY
    return PoliteClient(
        config.BDL_BASE_URL,
        headers=headers,
        cache_dir=config.RAW_DIR / f"bdl_{snapshot}" / "http_cache",
        max_requests_per_hour=config.BDL_MAX_REQUESTS_PER_HOUR,
    )


def fetch_unit_variables(c: PoliteClient, unit_id: str, var_ids: Sequence[str], years: Sequence[int]) -> dict:
    return c.get_json(f"/data/by-unit/{unit_id}", {"var-id": list(var_ids), "year": [str(y) for y in years],
                                                    "format": "json", "page-size": 100})


def to_rows(payload: dict, area_slug: str) -> list[dict]:
    rows = []
    for res in payload.get("results", []):
        for v in res.get("values", []):
            rows.append({
                "area": area_slug,
                "bdl_unit": payload.get("unitId"),
                "unit_name": payload.get("unitName"),
                "var_id": str(res.get("id")),
                "year": int(v["year"]),
                "value": v.get("val"),
                "attr_id": v.get("attrId"),
            })
    return rows


def run(snapshot: str, areas: Sequence[str], years: Sequence[int], var_ids: Sequence[str] = (POPULATION_TOTAL,)):
    c = client(snapshot)
    raw_dir = config.RAW_DIR / f"bdl_{snapshot}"
    raw_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for slug in areas:
        unit = config.AREAS[slug]["bdl_unit"]
        payload = fetch_unit_variables(c, unit, var_ids, years)
        (raw_dir / f"by_unit_{unit}_{'-'.join(var_ids)}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        got = to_rows(payload, slug)
        log.info("%s (%s): %s values", slug, unit, len(got))
        rows += got
    meta = {v: c.get_json(f"/variables/{v}", {"format": "json"}) for v in var_ids}
    (raw_dir / "variables.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    df = pd.DataFrame(rows)
    out = config.INTERIM_DIR / f"bdl_population_{snapshot}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    log.info("wrote %s (%s rows)", out, len(df))
    return out


def load_population(snapshot: str, year: int | None = None, var_id: str = POPULATION_TOTAL) -> pd.DataFrame:
    """area → population for `year` (default: latest year available for every area)."""
    df = pd.read_parquet(config.INTERIM_DIR / f"bdl_population_{snapshot}.parquet")
    df = df[df["var_id"] == var_id]
    if year is None:
        year = int(df.groupby("area")["year"].max().min())
    out = df[df["year"] == year][["area", "year", "value"]].rename(columns={"value": "population"})
    return out.reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True, help="download date, used in folder names")
    ap.add_argument("--areas", nargs="+", default=list(config.AREAS))
    ap.add_argument("--years", nargs="+", type=int, default=[2023, 2024, 2025])
    ap.add_argument("--var-ids", nargs="+", default=[POPULATION_TOTAL])
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    run(args.snapshot, args.areas, args.years, args.var_ids)


if __name__ == "__main__":
    main()
