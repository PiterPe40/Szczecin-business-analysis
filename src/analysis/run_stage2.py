"""Stage 2 end-to-end: CEIDG living businesses + BDL population → saturation tables (Parquet + DuckDB).

    python -m src.analysis.run_stage2 --snapshot 2026-12-07 --population-snapshot 2026-12-08

Prerequisites: CEIDG reports for the three voivodeships (stage 1 ingest) and
`python -m src.ingest.bdl --snapshot <population-snapshot>`.
"""
from __future__ import annotations

import argparse
import logging

import duckdb
import pandas as pd

from src import config
from src.analysis.saturation import SaturationParams, apply_robustness, compare, density_long, robustness
from src.ingest import bdl
from src.transform import living_firms
from src.transform.pkd import PKD2025_SECTION_NAMES_EN
from src.viz import labels

log = logging.getLogger("stage2")

REGISTERED = ("AKTYWNY", "ZAWIESZONY", "WYLACZNIE_W_FORMIE_SPOLKI")


def run(snapshot: str, population_snapshot: str, area_slug: str = "szczecin") -> dict[str, pd.DataFrame]:
    firms = pd.read_parquet(living_firms.run(snapshot, list(config.AREAS)))
    population = bdl.load_population(population_snapshot)
    log.info("population (%s): %s", population["year"].iat[0], population.set_index("area")["population"].to_dict())

    div_labels = labels.division_labels(firms["pkd2025_division"].dropna().unique(), "en")
    runs = {
        "saturation_by_section": (SaturationParams(group_col="pkd2025_section"), PKD2025_SECTION_NAMES_EN),
        "saturation_by_division": (SaturationParams(), div_labels),
        "saturation_by_division_registered": (SaturationParams(statuses=REGISTERED), div_labels),
        "saturation_by_subclass": (SaturationParams(group_col="pkd2025_main"), None),
    }
    results: dict[str, pd.DataFrame] = {}
    for name, (params, lab) in runs.items():
        long = density_long(firms, population, params)
        table = apply_robustness(compare(long, params, lab), robustness(firms, population, params), params)
        table["snapshot_date"] = snapshot
        table["population_year"] = int(population["year"].iat[0])
        results[name] = table
        results[name.replace("saturation_", "density_long_")] = long
        log.info("%s: %s groups, raw flags %s, robust flags %s", name, len(table) - 1,
                 table["flag_raw"].value_counts().to_dict(), table["flag"].value_counts().to_dict())

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    for name, table in results.items():
        path = config.PROCESSED_DIR / f"{name}_{area_slug}_{snapshot}.parquet"
        table.to_parquet(path, index=False)
        con.execute(f"CREATE OR REPLACE VIEW stage2_{name} AS SELECT * FROM read_parquet('{path.as_posix()}')")
        log.info("wrote %s", path)
    con.close()

    all_row = results["saturation_by_division"].query("group == 'ALL'").iloc[0]
    log.info("ALL active per 1000: %s", {a: round(all_row[f"per1000_{a}"], 1) for a in config.AREAS})
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True, help="CEIDG report snapshot")
    ap.add_argument("--population-snapshot", required=True, help="BDL download date")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    run(args.snapshot, args.population_snapshot)


if __name__ == "__main__":
    main()
