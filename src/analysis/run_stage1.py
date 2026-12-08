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
from src.viz.survival_charts import BLUE, ORANGE, cohort_trend_chart, km_curves_chart, survival_bar_chart

log = logging.getLogger("stage1")


def division_labels(df: pd.DataFrame) -> dict:
    """English chart label per PKD 2025 division, e.g. '56 Food & beverage service'."""
    divisions = df["pkd2025_division"].dropna().unique()
    return {d: f"{d} {PKD2025_DIVISION_NAMES_EN.get(d, '')}".strip() for d in divisions}


def render_charts(results: dict, snapshot: str, base: SurvivalParams) -> None:
    """Stage 1 post charts: one thesis each. Titles are built from the numbers so they never go stale."""
    src = (f"Source: CEIDG (dane.biznes.gov.pl), sole proprietorships registered in Szczecin, snapshot {snapshot}. "
           "Kaplan–Meier estimate; a business counts as operating until it is closed in the registry "
           "(suspended = still registered). Industries: PKD 2025, older codes mapped with the official GUS key.")
    y0, y1 = base.date_range[0][:4], base.date_range[1][:4]
    out = config.CHARTS_DIR

    # 1 — ranking by industry after 5 years
    div = results["survival_by_division"]
    survival_bar_chart(
        div, horizon=5, out_path=out / f"01_survival_5y_by_industry_{snapshot}.png",
        title="Accountants and doctors last. Shops, transport and restaurants churn.",
        subtitle=(f"Share of Szczecin sole proprietorships still operating 5 years after start, "
                  f"15 largest industries, businesses started {y0}–{y1}"),
        source=src,
        note=("Finance & insurance auxiliaries are pulled down by insurance-agent registrations "
              "(see the agent chart)."),
    )

    # 2 — cohort trend: year 1 flat, years 2–3 easier
    c1, c3 = results["cohort_survival_1y"], results["cohort_survival_3y"]
    cohort_trend_chart(
        c1, c3, out / f"02_survival_trend_by_cohort_{snapshot}.png",
        title=(f"The 2014–2017 slump is over: {c3.share_alive.iloc[-1]:.0%} of new businesses "
               f"now survive 3 years"),
        subtitle="Share of Szczecin sole proprietorships still operating 1 and 3 years after start, by start year",
        source=src + " Only start years fully observable for the horizon are shown.",
    )

    # 3 — insurance agents vs everyone else
    curves = results["km_curves_agents_6629"]
    split = results["sens_all_agents_6629"].set_index("segment")
    med = split.loc["with_6629Z", "median_survival_years"]
    km_curves_chart(
        curves,
        {"without_6629Z": ("All other businesses", BLUE), "with_6629Z": ("Insurance agents", ORANGE)},
        out / f"03_insurance_agents_km_{snapshot}.png",
        title=f"Half of insurance-agent businesses close within {med:.0f} years.",
        subtitle=(f"Szczecin sole proprietorships declaring PKD 66.29 (insurance & pension auxiliary activities, "
                  f"n = {int(split.loc['with_6629Z', 'n']):,}) vs all others, started {y0}–{y1}"),
        source=src + " Shaded band: 95% confidence interval.",
    )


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

    results["km_curves_agents_6629"] = sensitivity.km_curves_by_secondary_code(firms, snapshot, base, "6629Z")
    results["sens_agents_closure_timing"] = sensitivity.closure_timing_by_secondary_code(firms, snapshot, base, "6629Z")

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    for name, table in results.items():
        path = config.PROCESSED_DIR / f"{name}_{area_slug}_{snapshot}.parquet"
        table.to_parquet(path, index=False)
        con.execute(f"CREATE OR REPLACE VIEW stage1_{name} AS SELECT * FROM read_parquet('{path.as_posix()}')")
        log.info("wrote %s", path)
    con.close()

    if charts:
        render_charts(results, snapshot, base)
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
