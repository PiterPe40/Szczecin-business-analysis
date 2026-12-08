"""CEIDG "zarejestrowane działalności" report → living businesses per study area (stage 2).

Uses the same pseudonymised schema as stage 1 (ceidg_clean.report_to_rows): no names, NIP, REGON,
phone or e-mail; addresses kept locally only.

    python -m src.transform.living_firms --snapshot 2026-12-07 --areas szczecin poznan gdansk
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Sequence

import pandas as pd

from src import config
from src.transform import ceidg_clean

log = logging.getLogger("living_firms")


def interim_path(snapshot: str) -> Path:
    return config.INTERIM_DIR / f"ceidg_living_areas_{snapshot}.parquet"


def build(snapshot: str, areas: Sequence[str]) -> pd.DataFrame:
    reports = config.ceidg_reports_dir(snapshot)
    frames = []
    cache: dict[str, pd.DataFrame] = {}
    for slug in areas:
        area = config.AREAS[slug]
        woj = area["voivodeship"]
        if woj not in cache:
            path = ceidg_clean.latest_report(reports.parent, woj)
            if path is None:
                raise FileNotFoundError(f"no report for {woj} in {reports}")
            cache[woj] = ceidg_clean.read_report(path)
            cache[woj].attrs["file"] = path.name
        column, value = area["report_filter"]
        rows = ceidg_clean.report_to_rows(cache[woj], column=column, value=value)
        rows["area"] = slug
        rows["report_file"] = cache[woj].attrs["file"]
        log.info("%s: %s living businesses (%s == %s, %s)", slug, len(rows), column, value, rows["report_file"].iat[0])
        frames.append(rows)
    df = pd.concat(frames, ignore_index=True)
    df["snapshot_date"] = snapshot
    for col in ("start_date", "end_date", "suspension_date", "resumption_date"):
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def run(snapshot: str, areas: Sequence[str]) -> Path:
    df = build(snapshot, areas)
    out = interim_path(snapshot)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    log.info("wrote %s (%s rows)", out, len(df))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--areas", nargs="+", default=list(config.AREAS))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    run(args.snapshot, args.areas)


if __name__ == "__main__":
    main()
