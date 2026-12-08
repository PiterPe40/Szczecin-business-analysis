"""Stage 1 sensitivity analyses (see docs/methodology_stage1.md, "Analizy wrażliwości").

1. PKD-2007-only: survival restricted to records whose main PKD was declared in PKD 2007, compared
   per division with the main result. Flags divisions where S(5) differs by more than `threshold_pp`.
   Caveat: living firms migrate to PKD 2025 when they update their entry, closed ones never do, so
   the subset over-represents closures (selection on outcome) — the difference measures that bias,
   not only PKD-mapping error.
2. Recent window: the same per-division table with a later `date_range` (default from 2018), plus
   cohort trends of S(1) and S(3) by start year for the largest divisions.

All functions take SurvivalParams, so phase 2 can re-run them for any pkd_codes / area.
"""
from __future__ import annotations

from dataclasses import replace

import pandas as pd

from src.analysis.survival import SurvivalParams, cohort_survival, prepare_durations, survival_table

COMPARE_COLS = ["n", "events", "surv_1y", "surv_3y", "surv_5y", "reliable"]


def compare_tables(main: pd.DataFrame, variant: pd.DataFrame, suffix: str, horizon: int = 5,
                   threshold_pp: float = 5.0) -> pd.DataFrame:
    """Join two survival tables on `group`; add diff of S(horizon) in p.p. and a flag."""
    keep = ["group", "label"] if "label" in main else ["group"]
    left = main[keep + COMPARE_COLS]
    right = variant[["group"] + COMPARE_COLS].rename(columns={c: f"{c}_{suffix}" for c in COMPARE_COLS})
    out = left.merge(right, on="group", how="left")
    s, sv = f"surv_{horizon}y", f"surv_{horizon}y_{suffix}"
    out[f"diff_{horizon}y_pp"] = (out[sv] - out[s]) * 100
    both_reliable = out["reliable"] & out[f"reliable_{suffix}"].fillna(False).astype(bool)
    out[f"flag_diff_{horizon}y_gt_{threshold_pp:g}pp"] = both_reliable & (out[f"diff_{horizon}y_pp"].abs() > threshold_pp)
    return out


def pkd2007_only_comparison(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, labels: dict | None = None,
                            threshold_pp: float = 5.0) -> pd.DataFrame:
    """Sensitivity (1): main result vs records with pkd_year == 2007, per base.group_col."""
    main = survival_table(prepare_durations(firms, snapshot, base), base, labels)
    p07 = replace(base, pkd_year=2007)
    var = survival_table(prepare_durations(firms, snapshot, p07), p07, labels)
    return compare_tables(main, var, "pkd2007", horizon=5, threshold_pp=threshold_pp)


def recent_window_comparison(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, labels: dict | None = None,
                             start: str = "2018-01-01", threshold_pp: float = 5.0) -> pd.DataFrame:
    """Sensitivity (2a): main result vs a later start-date window, per base.group_col (S(5) compared)."""
    main = survival_table(prepare_durations(firms, snapshot, base), base, labels)
    pr = replace(base, date_range=(start, base.date_range[1]))
    var = survival_table(prepare_durations(firms, snapshot, pr), pr, labels)
    return compare_tables(main, var, f"from{start[:4]}", horizon=5, threshold_pp=threshold_pp)


def top_groups(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, k: int = 10) -> list[str]:
    prepared = prepare_durations(firms, snapshot, base)
    return prepared[base.group_col].value_counts().head(k).index.tolist()


def cohort_trends(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, groups: list[str],
                  horizons: tuple[int, ...] = (1, 3), labels: dict | None = None) -> pd.DataFrame:
    """Sensitivity (2b): share alive after h years per start-year cohort, per group (long format).

    Only fully observable cohorts are included (cohort_survival), so no censoring assumption.
    """
    prepared = prepare_durations(firms, snapshot, base)
    prepared = prepared[prepared[base.group_col].isin(groups)]
    parts = [cohort_survival(prepared, snapshot, h, by=[base.group_col, "start_year"]) for h in horizons]
    out = pd.concat(parts, ignore_index=True).rename(columns={base.group_col: "group"})
    if labels:
        out["label"] = out["group"].map(labels).fillna(out["group"])
    out["reliable"] = out["n"] >= 30  # per-cohort cells are small; flag below 30 firms
    return out


def trend_summary(trends: pd.DataFrame, early: tuple[int, int] = (2012, 2017), late_from: int = 2018) -> pd.DataFrame:
    """Mean cohort share alive in early vs late cohorts, per group and horizon (difference in p.p.)."""
    t = trends.copy()
    t["period"] = pd.NA
    t.loc[t["start_year"].between(*early), "period"] = "early"
    t.loc[t["start_year"] >= late_from, "period"] = "late"
    t = t.dropna(subset=["period"])
    # firm-weighted share (alive / n) per period
    g = t.groupby(["group", "horizon_years", "period"])[["alive", "n"]].sum()
    g["share"] = g["alive"] / g["n"]
    wide = g["share"].unstack("period").reset_index()
    wide["diff_pp"] = (wide["late"] - wide["early"]) * 100
    wide["early_cohorts"] = f"{early[0]}–{early[1]}"
    wide["late_cohorts"] = f"{late_from}+"
    return wide


def secondary_code_split(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, code: str,
                         pkd_codes: list[str] | None = None) -> pd.DataFrame:
    """Survival of a segment split by whether `code` appears among the declared PKD codes (pkd_all).

    Used to show that a division's result is driven by a sub-population, e.g. division 63 vs records
    that also declare 66.29.Z (insurance / financial agents). `code` is matched in both PKD versions
    as stored in pkd_all (original codes).
    """
    code = code.replace(".", "")
    has = firms["pkd_all"].map(lambda a: a is not None and code in list(a))
    p = replace(base, pkd_codes=pkd_codes, group_col=base.group_col)
    rows = []
    for name, sub in [("all", firms), (f"with_{code}", firms[has]), (f"without_{code}", firms[~has])]:
        t = survival_table(prepare_durations(sub, snapshot, p), p)
        r = t[t["group"] == "ALL"].iloc[0].to_dict()
        rows.append({"segment": name, "pkd_codes": ",".join(pkd_codes or []), "secondary_code": code, **r})
    return pd.DataFrame(rows).drop(columns=["group", "group_col"])


def km_curves_by_secondary_code(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, code: str,
                                max_years: float = 10) -> pd.DataFrame:
    """KM curves (long format) for records with / without `code` among declared PKD codes."""
    from src.analysis.survival import km_curve

    code = code.replace(".", "")
    has = firms["pkd_all"].map(lambda a: a is not None and code in list(a))
    parts = []
    for name, sub in [(f"with_{code}", firms[has]), (f"without_{code}", firms[~has])]:
        c = km_curve(prepare_durations(sub, snapshot, base), max_years=max_years)
        c.insert(0, "segment", name)
        parts.append(c)
    return pd.concat(parts, ignore_index=True)


def closure_timing_by_secondary_code(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, code: str,
                                     window_months: tuple[float, float] = (11, 13)) -> pd.DataFrame:
    """Share of closures that happen within `window_months` after start, with / without `code`.

    Detects fixed-term patterns (e.g. 12-month agent contracts): a spike vs the rest of the population.
    """
    code = code.replace(".", "")
    has = firms["pkd_all"].map(lambda a: a is not None and code in list(a))
    lo, hi = window_months
    rows = []
    for name, sub in [(f"with_{code}", firms[has]), (f"without_{code}", firms[~has])]:
        d = prepare_durations(sub, snapshot, base)
        months = d.loc[d["event"] == 1, "duration_years"] * 12
        rows.append({
            "segment": name,
            "closures": len(months),
            "window_months": f"{lo:g}-{hi:g}",
            "share_in_window": float(((months >= lo) & (months < hi)).mean()) if len(months) else float("nan"),
            "share_within_hi": float((months < hi).mean()) if len(months) else float("nan"),
            "median_months_to_close": float(months.median()) if len(months) else float("nan"),
        })
    return pd.DataFrame(rows)
