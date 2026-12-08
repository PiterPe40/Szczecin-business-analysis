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
from src.analysis import sensitivity
from src.analysis.survival import SurvivalParams, cohort_survival, prepare_durations, survival_table
from src.transform import ceidg_clean
from src.transform.pkd import PKD2025_DIVISION_NAMES_EN, PKD2025_SECTION_NAMES_EN
from src.viz.survival_charts import survival_bar_chart

log = logging.getLogger("stage1")


def division_labels(df: pd.DataFrame) -> dict:
    """English chart label per PKD 2025 division, e.g. '56 Food & beverage service'."""
    divisions = df["pkd2025_division"].dropna().unique()
    return {d: f"{d} {PKD2025_DIVISION_NAMES_EN.get(d, '')}".strip() for d in divisions}


def run(snapshot: str, area_slug: str = "szczecin", charts: bool = True) -> None:
    interim = ceidg_clean.run(snapshot, area_slug)  # cheap; always rebuild so outputs match raw data
    firms = pd.read_parquet(interim)
    unmapped = firms["pkd_main"].notna() & firms["pkd2025_main"].isna()
    if unmapped.any():
        log.warning("%s records have a PKD code that could not be mapped to PKD 2025", int(unmapped.sum()))

    results = {}
    base = SurvivalParams()
    for name, params, labels in [
        ("survival_by_section", SurvivalParams(group_col="pkd2025_section"), PKD2025_SECTION_NAMES_EN),
        ("survival_by_division", SurvivalParams(group_col="pkd2025_division"), division_labels(firms)),
        ("survival_by_section_susp_exit", SurvivalParams(group_col="pkd2025_section", suspension_as_exit=True), PKD2025_SECTION_NAMES_EN),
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

    # Sensitivity analyses (docs/methodology_stage1.md)
    div = SurvivalParams(group_col="pkd2025_division")
    div_labels = division_labels(firms)
    results["sens_pkd2007_only_by_division"] = sensitivity.pkd2007_only_comparison(firms, snapshot, div, div_labels)
    results["sens_from2018_by_division"] = sensitivity.recent_window_comparison(firms, snapshot, div, div_labels, start="2018-01-01")
    top10 = sensitivity.top_groups(firms, snapshot, div, k=10)
    trends = sensitivity.cohort_trends(firms, snapshot, div, top10, horizons=(1, 3), labels=div_labels)
    results["sens_cohort_trend_top10_divisions"] = trends
    results["sens_cohort_trend_summary"] = sensitivity.trend_summary(trends)
    # Division 63 is dragged down by insurance/financial agents (secondary 66.29.Z); see pkd_mapping.md
    results["sens_div63_agents_6629"] = sensitivity.secondary_code_split(firms, snapshot, div, "6629Z", pkd_codes=["63"])
    results["sens_all_agents_6629"] = sensitivity.secondary_code_split(firms, snapshot, div, "6629Z")
    for name in ("sens_pkd2007_only_by_division", "sens_from2018_by_division"):
        t = results[name]
        flag = [c for c in t.columns if c.startswith("flag_")][0]
        log.info("%s: %s of %s reliable divisions flagged (%s)", name, int(t[flag].sum()), int(t["reliable"].sum()) - 1, flag)

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    for name, table in results.items():
        path = config.PROCESSED_DIR / f"{name}_{area_slug}_{snapshot}.parquet"
        table.to_parquet(path, index=False)
        con.execute(f"CREATE OR REPLACE VIEW stage1_{name} AS SELECT * FROM read_parquet('{path.as_posix()}')")
        log.info("wrote %s", path)
    con.close()

    if charts:
        source = f"Source: CEIDG (dane.biznes.gov.pl), sole proprietorships registered in Szczecin, snapshot {snapshot}. Kaplan–Meier estimate. Industries: PKD 2025 (PKD 2007 codes mapped with the official GUS key)."
        for h in base.horizons:
            survival_bar_chart(
                results["survival_by_division"],
                horizon=h,
                out_path=config.CHARTS_DIR / f"01_survival_{h}y_by_division_{snapshot}.png",
                title=f"How many Szczecin businesses survive {h} year{'s' if h > 1 else ''}?",
                subtitle=f"Sole proprietorships started {base.date_range[0][:4]}–{base.date_range[1][:4]}, 15 largest industries (PKD 2025 division)",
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
