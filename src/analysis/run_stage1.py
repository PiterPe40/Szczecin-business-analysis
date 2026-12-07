"""Stage 1 end-to-end: interim CEIDG table → survival tables (Parquet + DuckDB) → charts.

    python -m src.analysis.run_stage1 --snapshot 2026-12-07

Every number in stage 1 posts must be reproducible by this script.
"""
from __future__ import annotations

import argparse
import logging

import duckdb
import pandas as pd

from src import config
from src.analysis.survival import SurvivalParams, cohort_survival, prepare_durations, survival_table
from src.transform import ceidg_clean
from src.transform.pkd import PKD2007_DIVISION_NAMES_EN, PKD2007_SECTION_NAMES_EN
from src.viz.survival_charts import survival_bar_chart

log = logging.getLogger("stage1")


def division_labels(df: pd.DataFrame) -> dict:
    """English chart label per division, e.g. '56 Food & beverage service' (PKD 2007 names)."""
    divisions = df["pkd_division"].dropna().unique()
    return {d: f"{d} {PKD2007_DIVISION_NAMES_EN.get(d, '')}".strip() for d in divisions}


def run(snapshot: str, area_slug: str = "szczecin", charts: bool = True) -> None:
    interim = config.INTERIM_DIR / f"ceidg_firms_{area_slug}_{snapshot}.parquet"
    if not interim.exists():
        ceidg_clean.run(snapshot, area_slug)
    firms = pd.read_parquet(interim)

    results = {}
    base = SurvivalParams()
    for name, params, labels in [
        ("survival_by_section", SurvivalParams(group_col="pkd_section"), PKD2007_SECTION_NAMES_EN),
        ("survival_by_division", SurvivalParams(group_col="pkd_division"), division_labels(firms)),
        ("survival_by_section_susp_exit", SurvivalParams(group_col="pkd_section", suspension_as_exit=True), PKD2007_SECTION_NAMES_EN),
    ]:
        prepared = prepare_durations(firms, snapshot, params)
        table = survival_table(prepared, params, labels)
        table["snapshot_date"] = snapshot
        table["area"] = area_slug
        results[name] = table
        log.info("%s: %s firms, %s groups", name, len(prepared), len(table) - 1)

    prepared = prepare_durations(firms, snapshot, base)
    results["cohort_survival_1y"] = cohort_survival(prepared, snapshot, 1)
    results["cohort_survival_3y"] = cohort_survival(prepared, snapshot, 3)
    results["cohort_survival_5y"] = cohort_survival(prepared, snapshot, 5)

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    for name, table in results.items():
        path = config.PROCESSED_DIR / f"{name}_{area_slug}_{snapshot}.parquet"
        table.to_parquet(path, index=False)
        con.execute(f"CREATE OR REPLACE VIEW stage1_{name} AS SELECT * FROM read_parquet('{path.as_posix()}')")
        log.info("wrote %s", path)
    con.close()

    if charts:
        source = f"Source: CEIDG (dane.biznes.gov.pl), sole proprietorships registered in Szczecin, snapshot {snapshot}. Kaplan–Meier estimate."
        for h in base.horizons:
            survival_bar_chart(
                results["survival_by_division"],
                horizon=h,
                out_path=config.CHARTS_DIR / f"01_survival_{h}y_by_division_{snapshot}.png",
                title=f"How many Szczecin businesses survive {h} year{'s' if h > 1 else ''}?",
                subtitle=f"Sole proprietorships started {base.date_range[0][:4]}–{base.date_range[1][:4]}, 15 largest industries (PKD division)",
                source=source,
            )
        log.info("charts written to %s", config.CHARTS_DIR)

    overall = results["survival_by_section"].query("group == 'ALL'").iloc[0]
    log.info(
        "ALL: n=%s, 1y=%.1f%%, 3y=%.1f%%, 5y=%.1f%%",
        overall["n"], overall["surv_1y"] * 100, overall["surv_3y"] * 100, overall["surv_5y"] * 100,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--area-slug", default="szczecin")
    ap.add_argument("--no-charts", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    run(args.snapshot, args.area_slug, charts=not args.no_charts)


if __name__ == "__main__":
    main()
