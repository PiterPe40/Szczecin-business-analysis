"""Raw CEIDG snapshot (details.jsonl) → anonymised interim table.

Output: data/interim/ceidg_firms_<area>_<snapshot>.parquet, one row per CEIDG record.

Personal data policy (CLAUDE.md): owner names, NIP/REGON, phone, e-mail, www and company name are
dropped here. The business address is kept *locally* (data/ is git-ignored) because stage 3 needs
it for geocoding; it must never be published at record level.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

from src import config
from src.transform import pkd

log = logging.getLogger(__name__)

ADDRESS_FIELDS = ["ulica", "budynek", "kod", "miasto", "gmina", "powiat", "wojewodztwo", "terc", "simc", "ulic"]


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def flatten_firm(firm: dict) -> dict:
    addr = firm.get("adresDzialalnosci") or {}
    main = firm.get("pkdGlowny") or {}
    codes = [pkd.normalize_code(p.get("kod")) for p in firm.get("pkd") or []]
    main_code = pkd.normalize_code(main.get("kod"))
    pkd_year = str(firm.get("rokPkd") or "").strip() or None
    status = firm.get("status")
    end_date = firm.get("dataZakonczenia") or firm.get("dataWykreslenia")
    row = {
        "firm_id": str(firm.get("id", "")).upper(),
        "status": status,
        "status_number": firm.get("numerStatusu"),
        "start_date": firm.get("dataRozpoczecia"),
        "end_date": end_date,
        "end_date_source": "dataZakonczenia" if firm.get("dataZakonczenia") else ("dataWykreslenia" if end_date else None),
        "deregistration_date": firm.get("dataWykreslenia"),
        "suspension_date": firm.get("dataZawieszenia"),
        "resumption_date": firm.get("dataWznowienia"),
        "pkd_year": pkd_year,
        "pkd_main": main_code,
        "pkd_main_name": main.get("nazwa"),
        "pkd_division": pkd.division(main_code),
        "pkd_section": pkd.section_pkd2007(main_code) if pkd_year == "2007" else None,
        "pkd_all": sorted({c for c in codes if c}),
        "n_pkd": len({c for c in codes if c}),
        "is_civil_partnership_member": bool(firm.get("spolki")),
        "n_extra_addresses": len(firm.get("adresyDzialalnosciDodatkowe") or []),
    }
    row.update({f"addr_{k}": addr.get(k) for k in ADDRESS_FIELDS})
    return row


def build_firms_table(details: list[dict], area_terc: str | None = config.SZCZECIN_TERC) -> pd.DataFrame:
    df = pd.DataFrame([flatten_firm(f) for f in details])
    if df.empty:
        return df
    df = df.drop_duplicates("firm_id", keep="last")
    for col in ["start_date", "end_date", "deregistration_date", "suspension_date", "resumption_date"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    if area_terc:
        # gmina filter in the API is by name; TERC check guards against same-named gminas.
        in_area = df["addr_terc"].fillna("").str.startswith(area_terc)
        log.info("TERC %s filter keeps %s of %s records", area_terc, int(in_area.sum()), len(df))
        df["in_area_terc"] = in_area
    return df.reset_index(drop=True)


def run(snapshot: str, area_slug: str = "szczecin", area_terc: str | None = config.SZCZECIN_TERC) -> Path:
    snap_dir = config.RAW_DIR / f"ceidg_{area_slug}_{snapshot}"
    details = _read_jsonl(snap_dir / "details.jsonl")
    if not details:
        raise SystemExit(f"no details.jsonl in {snap_dir} — run `python -m src.ingest.ceidg all` first")
    df = build_firms_table(details, area_terc)
    df["snapshot_date"] = pd.Timestamp(snapshot)
    out = config.INTERIM_DIR / f"ceidg_firms_{area_slug}_{snapshot}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    log.info("wrote %s (%s rows)", out, len(df))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--area-slug", default="szczecin")
    ap.add_argument("--area-terc", default=config.SZCZECIN_TERC)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(args.snapshot, args.area_slug, args.area_terc)


if __name__ == "__main__":
    main()
