"""Stage 1 end-to-end: interim CEIDG table → survival tables (Parquet + DuckDB) → charts.

    python -m src.analysis.run_stage1 --snapshot 2026-12-07

Every number in stage 1 posts must be reproducible by this script.
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import duckdb
import pandas as pd

from src import config
from src.analysis import anomalies, sensitivity
from src.analysis.survival import SurvivalParams, cohort_survival, prepare_durations, survival_table
from src.transform import ceidg_clean
from src.transform.pkd import PKD2025_DIVISION_NAMES_EN, PKD2025_SECTION_NAMES_EN
from src.viz import labels
from src.viz.survival_charts import AQUA, BLUE, MUTED_LINE, ORANGE, hazard_chart, two_panel_histogram, cohort_trend_chart, km_curves_chart, survival_bar_chart

log = logging.getLogger("stage1")


def division_labels(df: pd.DataFrame) -> dict:
    """English chart label per PKD 2025 division, e.g. '56 Food & beverage service'."""
    divisions = df["pkd2025_division"].dropna().unique()
    return {d: f"{d} {PKD2025_DIVISION_NAMES_EN.get(d, '')}".strip() for d in divisions}


def chart_path(name: str, snapshot: str, lang: str) -> Path:
    """outputs/charts/<name>_<snapshot>_<lang>.png"""
    return config.CHARTS_DIR / f"{name}_{snapshot}_{lang}.png"


def render_charts(results: dict, snapshot: str, base: SurvivalParams, langs: tuple[str, ...] = labels.LANGS) -> list[Path]:
    """Stage 1 post charts, one thesis each, in every requested language (labels from src/viz/labels.py).

    Titles are built from the numbers so they never go stale.
    """
    y0, y1 = base.date_range[0][:4], base.date_range[1][:4]
    div = results["survival_by_division"]
    c1, c3 = results["cohort_survival_1y"], results["cohort_survival_3y"]
    curves = results["km_steps_pkd6629"]
    split = results["sens_all_pkd6629"].set_index("segment")
    seg = results["sens_code_segments_summary"].set_index("segment")
    med = split.loc["pkd_6629", "median_survival_years"]
    h = 5
    written = []
    for lang in langs:
        T = lambda key, **kw: labels.text(key, lang, **kw)  # noqa: E731
        src = T("source", snapshot=labels.fmt_date(snapshot, lang))

        # 1 — ranking by industry after 5 years
        written.append(survival_bar_chart(
            div, horizon=h, out_path=chart_path("01_survival_5y_by_industry", snapshot, lang),
            title=T("c1_title"),
            subtitle=T("c1_subtitle", h=h, years_count=labels.years_word(h, lang, "count"), y0=y0, y1=y1),
            source=src, note=T("c1_note"),
            labels=labels.division_labels(div["group"].astype(str), lang),
            xlabel=T("c1_xlabel", h=h, years=labels.years_word(h, lang, "after")),
            avg_label=T("c1_avg", v="{v}"),
        ))

        # 2 — cohort trend: the 2014–2017 dip
        written.append(cohort_trend_chart(
            c1, c3, chart_path("02_survival_trend_by_cohort", snapshot, lang),
            title=T("c2_title", v=labels.fmt_pct(c3.share_alive.iloc[-1])),
            subtitle=T("c2_subtitle"),
            source=src + T("c2_source_extra"),
            series_names=(T("c2_series_1"), T("c2_series_3")),
            xlabel=T("c2_xlabel"),
        ))

        # 3 — PKD 66.29 vs everyone else
        written.append(km_curves_chart(
            curves,
            {"rest": (T("c3_others"), BLUE), "pkd_6629": (T("c3_group"), ORANGE)},
            chart_path("03_pkd6629_km", snapshot, lang),
            title=T("c3_title", m=f"{med:.0f}"),
            subtitle=T("c3_subtitle", n=labels.fmt_int(split.loc["pkd_6629", "n"], lang), y0=y0, y1=y1),
            source=src + T("c3_source_extra"),
            xlabel=T("c3_xlabel"), ylabel=T("c3_ylabel"), steps=True,
        ))

        # 4 — is the month-12 cliff specific to PKD 66.29?
        written.append(km_curves_chart(
            results["km_steps_code_segments"],
            {"rest": (T("c4_rest"), MUTED_LINE), "pkd_6831": (T("c4_6831"), AQUA),
             "pkd_6622": (T("c4_6622"), BLUE), "pkd_6629": (T("c4_6629"), ORANGE)},
            chart_path("04_month12_cliff_by_pkd", snapshot, lang),
            title=T("c4_title", d=labels.fmt_pct(seg.loc["pkd_6629", "drop_9m_13m_pp"] / 100)),
            subtitle=T("c4_subtitle", y0=y0, y1=y1,
                       overlap=labels.fmt_int(seg.loc["pkd_6629", "also_in_6622"], lang)),
            source=src + T("c3_source_extra") + T("c4_source_extra"),
            xlabel=T("c3_xlabel"), ylabel=T("c3_ylabel"), steps=True, xmax=5, mark_years=(1,),
            label_width=16,
        ))

        # 5 — closure risk by month in business: the month-24 jump (end of preferential ZUS)
        haz = results["anomaly_population_hazard"]
        jumps = results["anomaly_window_jumps"].set_index(["group", "life_months"])
        dh = results["anomaly_division_hazard"]
        removed = int(results["anomaly_clusters"].loc[lambda t: t["artefact"], "n"].sum())
        written.append(hazard_chart(
            {T("c5_all"): (haz[haz["sample"] == "without_artefacts"], BLUE, 2.8),
             labels.division_label("96", lang): (dh[dh["group"] == "96"], ORANGE, 1.8)},
            chart_path("05_closure_risk_by_month", snapshot, lang),
            title=T("c5_title", r=labels.fmt_pct(jumps.loc[("ALL", "24-25"), "ratio"] - 1)),
            subtitle=T("c5_subtitle", y0=y0, y1=y1),
            source=T("source_hazard", snapshot=labels.fmt_date(snapshot, lang))
            + T("c5_source_extra", n=labels.fmt_int(removed, lang)),
            bands=[(6, 7, T("c5_band_start"), False), (24, 25, T("c5_band_zus"), True)],
            xlabel=T("c5_xlabel"), ylabel=T("c5_ylabel"), decimal_comma=(lang == "pl"),
        ))

        # 6 — days to closure: the 66.29 template closes on one date, everyone else does not
        hb = results["sens_template_closure_days_5d"]
        ctx = hb.groupby("group").first()
        n_t = int(ctx.loc["template_6629", "group_firms"])
        written.append(two_panel_histogram(
            hb,
            [("template_6629", T("c6_panel_a", n=labels.fmt_int(n_t, lang)), ORANGE),
             ("other_closed", T("c6_panel_b", n=labels.fmt_int(ctx.loc["other_closed", "group_closures"], lang)),
              MUTED_LINE)],
            chart_path("06_days_to_closure_template", snapshot, lang),
            title=T("c6_title", n=labels.fmt_int(n_t, lang)),
            subtitle=T("c6_subtitle", lo=int(hb["bin_from"].min()), hi=int(hb["bin_to"].max()), y0=y0, y1=y1),
            source=T("c6_source", a_lo=labels.fmt_pct(ctx.loc["template_6629", "set_min_share_start_day1"]).rstrip("%"),
                     a_hi=labels.fmt_pct(ctx.loc["template_6629", "set_max_share_start_day1"]),
                     b=labels.fmt_pct(ctx.loc["other_closed", "group_share_start_day1"]),
                     snapshot=labels.fmt_date(snapshot, lang)),
            xlabel=T("c6_xlabel"), ylabel=T("c6_ylabel"), vline=(365.5, T("c6_vline")), decimal_comma=(lang == "pl"),
        ))
    return written


def run(snapshot: str, area_slug: str = "szczecin", charts: bool = True,
        langs: tuple[str, ...] = labels.LANGS) -> None:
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
    # Division 63 is dragged down by businesses declaring PKD 66.29; see pkd_mapping.md
    results["sens_div63_pkd6629"] = sensitivity.secondary_code_split(firms, snapshot, div, "6629Z", pkd_codes=["63"])
    results["sens_all_pkd6629"] = sensitivity.secondary_code_split(firms, snapshot, div, "6629Z")
    for name in ("sens_pkd2007_only_by_division", "sens_from2018_by_division"):
        t = results[name]
        flag = [c for c in t.columns if c.startswith("flag_")][0]
        log.info("%s: %s of %s reliable divisions flagged (%s)", name, int(t[flag].sum()), int(t["reliable"].sum()) - 1, flag)

    # Month-12 cliff: PKD 66.29 vs 66.22 (insurance agents) vs 68.31 (real estate agents) vs the rest
    results["sens_pkd6629_closure_timing"] = sensitivity.closure_timing_by_secondary_code(firms, snapshot, base, "6629Z")
    results["km_steps_pkd6629"] = sensitivity.km_step_curves(firms, snapshot, base, {"pkd_6629": ("6629Z",)})
    results["km_steps_code_segments"] = sensitivity.km_step_curves(firms, snapshot, base)
    results["sens_code_segments_summary"] = sensitivity.segment_summary(firms, snapshot, base)
    results["sens_pkd6629_cohort_drop"] = sensitivity.cohort_year_one_drop(firms, snapshot, base)
    # Hypothesis tests for the cliff ("grant" vs "cooperation programme"); see pkd_mapping.md
    results["sens_pkd6629_start_month"] = pd.concat([
        sensitivity.start_month_distribution(firms, snapshot, base),
        sensitivity.start_month_distribution(firms, snapshot, base, years=(2016, 2024))], ignore_index=True)
    results["sens_pkd6629_closure_days"] = sensitivity.closure_day_histogram(firms, snapshot, base)
    results["sens_code_set_scan"] = sensitivity.code_set_scan(firms, snapshot, base, min_n=30)
    results["sens_template_closure_days_5d"] = sensitivity.closure_day_bins(
        firms, snapshot, base, sensitivity.template_code_sets(results["sens_code_set_scan"]))

    # Registration-artefact detection across the sample (criteria pre-registered in methodology_stage1.md (4))
    clusters, spikes, cluster_of = anomalies.cluster_metrics(firms, snapshot, base)
    artefact = cluster_of.isin(clusters.loc[clusters["artefact"], "cluster_id"])
    results["anomaly_clusters"] = clusters
    results["anomaly_artefact_spikes"] = spikes
    results["anomaly_window_jumps"] = anomalies.window_jumps(firms, snapshot, base).assign(
        label=lambda t: t["group"].map(div_labels).fillna(t["group"]))
    results["anomaly_jump_subclasses"] = anomalies.jump_subclasses(firms, snapshot, results["anomaly_window_jumps"], base)
    prepared = prepare_durations(firms, snapshot, base)
    results["anomaly_population_hazard"] = pd.concat([
        anomalies.life_table(prepared, 60).assign(sample="all"),
        anomalies.life_table(prepared[~artefact.reindex(prepared.index, fill_value=False)], 60).assign(sample="without_artefacts"),
    ], ignore_index=True)
    results["anomaly_ranking_comparison"] = anomalies.ranking_comparison(firms, snapshot, artefact, div, label_map=div_labels)
    clean = prepared[~artefact.reindex(prepared.index, fill_value=False)]
    results["anomaly_division_hazard"] = pd.concat([
        anomalies.life_table(clean[clean["pkd2025_division"] == code], 60).assign(group=code)
        for code in ("96", "43", "85")], ignore_index=True)
    log.info("artefact clusters: %s of %s (%s firms)", int(clusters["artefact"].sum()), len(clusters), int(artefact.sum()))

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    for name, table in results.items():
        path = config.PROCESSED_DIR / f"{name}_{area_slug}_{snapshot}.parquet"
        table.to_parquet(path, index=False)
        con.execute(f"CREATE OR REPLACE VIEW stage1_{name} AS SELECT * FROM read_parquet('{path.as_posix()}')")
        log.info("wrote %s", path)
    con.close()

    if charts:
        render_charts(results, snapshot, base, langs)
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
    ap.add_argument("--lang", choices=["pl", "en", "both"], default="both",
                    help="chart language(s); files get a _pl / _en suffix")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    langs = labels.LANGS if args.lang == "both" else (args.lang,)
    run(args.snapshot, args.area_slug, charts=not args.no_charts, langs=langs)


if __name__ == "__main__":
    main()
