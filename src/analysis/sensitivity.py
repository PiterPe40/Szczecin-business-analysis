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


def _seg(code: str, has: bool = True) -> str:
    c = code.replace(".", "").removesuffix("Z")
    return f"pkd_{c}" if has else f"not_pkd_{c}"


def secondary_code_split(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, code: str,
                         pkd_codes: list[str] | None = None) -> pd.DataFrame:
    """Survival of a segment split by whether `code` appears among the declared PKD codes (pkd_all).

    Used to show that a division's result is driven by a sub-population, e.g. division 63 vs records
    that also declare 66.29.Z. `code` is matched in both PKD versions as stored in pkd_all (original
    codes). Segments: "all", "pkd_<code>" (declares it), "not_pkd_<code>".
    """
    code = code.replace(".", "")
    has = firms["pkd_all"].map(lambda a: a is not None and code in list(a))
    p = replace(base, pkd_codes=pkd_codes, group_col=base.group_col)
    rows = []
    for name, sub in [("all", firms), (_seg(code), firms[has]), (_seg(code, False), firms[~has])]:
        t = survival_table(prepare_durations(sub, snapshot, p), p)
        r = t[t["group"] == "ALL"].iloc[0].to_dict()
        rows.append({"segment": name, "pkd_codes": ",".join(pkd_codes or []), "secondary_code": code, **r})
    return pd.DataFrame(rows).drop(columns=["group", "group_col"])


def closure_timing_by_secondary_code(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, code: str,
                                     window_months: tuple[float, float] = (11, 13)) -> pd.DataFrame:
    """Share of closures that happen within `window_months` after start, with / without `code`.

    Detects fixed-term patterns (a spike around month 12) vs the rest of the population.
    """
    code = code.replace(".", "")
    has = firms["pkd_all"].map(lambda a: a is not None and code in list(a))
    lo, hi = window_months
    rows = []
    for name, sub in [(_seg(code), firms[has]), (_seg(code, False), firms[~has])]:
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


# --------------------------------------------------------------------------- code-defined segments
# A firm belongs to a segment when any of its declared PKD codes (main or additional, as filed — the
# three codes below keep the same symbol in PKD 2007 and 2025) is in the segment's list. Segments may
# overlap; "rest" = firms in none of them.
CODE_SEGMENTS: dict[str, tuple[str, ...]] = {
    "pkd_6629": ("6629Z",),  # insurance & pension auxiliary activities n.e.c.
    "pkd_6622": ("6622Z",),  # insurance agents and brokers
    "pkd_6831": ("6831Z",),  # real estate agencies
}


def segment_masks(firms: pd.DataFrame, segments: dict[str, tuple[str, ...]] = CODE_SEGMENTS) -> dict[str, pd.Series]:
    codes = firms["pkd_all"].map(lambda a: set(a) if a is not None else set())
    masks = {name: codes.map(lambda s, cs=frozenset(cs): bool(s & cs)) for name, cs in segments.items()}
    any_seg = pd.concat(masks.values(), axis=1).any(axis=1)
    masks["rest"] = ~any_seg
    return masks


def km_step_curves(firms: pd.DataFrame, snapshot: str, base: SurvivalParams,
                   segments: dict[str, tuple[str, ...]] = CODE_SEGMENTS, max_years: float = 10,
                   only: tuple[str, ...] | None = None) -> pd.DataFrame:
    """Exact Kaplan–Meier step functions (one row per event time) with 95% CI, long format."""
    from lifelines import KaplanMeierFitter

    parts = []
    for name, mask in segment_masks(firms, segments).items():
        if only and name not in only:
            continue
        d = prepare_durations(firms[mask], snapshot, base)
        if d.empty:
            continue
        kmf = KaplanMeierFitter().fit(d["duration_years"], d["event"])
        sf = kmf.survival_function_.iloc[:, 0]
        ci = kmf.confidence_interval_survival_function_
        et = kmf.event_table
        c = pd.DataFrame({"segment": name, "t_years": sf.index, "surv": sf.to_numpy(),
                          "lo": ci.iloc[:, 0].to_numpy(), "hi": ci.iloc[:, 1].to_numpy(),
                          "at_risk": et["at_risk"].reindex(sf.index).to_numpy()})
        parts.append(c[c["t_years"] <= max_years])
    return pd.concat(parts, ignore_index=True)


def _alive_at(d: pd.DataFrame, months: float) -> pd.Series:
    return ~((d["event"] == 1) & (d["duration_years"] * 12 < months))


def segment_summary(firms: pd.DataFrame, snapshot: str, base: SurvivalParams,
                    segments: dict[str, tuple[str, ...]] = CODE_SEGMENTS,
                    window_months: tuple[float, float] = (11, 13)) -> pd.DataFrame:
    """Per segment: size, KM S(9 months / 1 / 13 months / 3 / 5 years), median, closure timing."""
    from lifelines import KaplanMeierFitter

    lo, hi = window_months
    masks = segment_masks(firms, segments)
    window = prepare_durations(firms, snapshot, base).index  # overlaps are counted inside the analysis window
    masks = {k: v.loc[window] for k, v in masks.items()}
    firms = firms.loc[window]
    if "pkd_6629" in masks and "pkd_6622" in masks:
        masks = {**masks, "pkd_6629_without_6622": masks["pkd_6629"] & ~masks["pkd_6622"],
                 "pkd_6629_and_6622": masks["pkd_6629"] & masks["pkd_6622"]}
    rows = []
    for name, mask in masks.items():
        d = prepare_durations(firms[mask], snapshot, base)
        if d.empty:
            continue
        kmf = KaplanMeierFitter().fit(d["duration_years"], d["event"])
        months = d.loc[d["event"] == 1, "duration_years"] * 12
        rows.append({
            "segment": name,
            "codes": ",".join(segments.get(name, ())) or {"rest": "none of the above",
                                                            "pkd_6629_without_6622": "6629Z, not 6622Z",
                                                            "pkd_6629_and_6622": "6629Z and 6622Z"}[name],
            "n": len(d),
            "events": int(d["event"].sum()),
            "surv_9m": float(kmf.predict(9 / 12)),
            "surv_1y": float(kmf.predict(1.0)),
            "surv_13m": float(kmf.predict(13 / 12)),
            "surv_3y": float(kmf.predict(3.0)),
            "surv_5y": float(kmf.predict(5.0)),
            "drop_9m_13m_pp": float(kmf.predict(9 / 12) - kmf.predict(13 / 12)) * 100,
            "median_survival_years": float(kmf.median_survival_time_),
            "closures_share_months_11_13": float(((months >= lo) & (months < hi)).mean()),
            "median_months_to_close": float(months.median()),
            "also_in_6629": int((mask & masks["pkd_6629"]).sum()) if "pkd_6629" in masks else None,
            "also_in_6622": int((mask & masks["pkd_6622"]).sum()) if "pkd_6622" in masks else None,
        })
    return pd.DataFrame(rows)


def cohort_year_one_drop(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, segment: str = "pkd_6629",
                         segments: dict[str, tuple[str, ...]] = CODE_SEGMENTS,
                         window_months: tuple[float, float] = (11, 13)) -> pd.DataFrame:
    """By start year: is the ~12-month cliff present in every cohort? Segment vs 'rest'.

    Only firms observable for at least `window_months[1]` months enter (no censoring needed):
    share alive at 9 and 13 months, the drop between them, and the share of the cohort that closed
    in months 11–13.
    """
    lo, hi = window_months
    snap = pd.Timestamp(snapshot)
    masks = segment_masks(firms, segments)
    if segment == "pkd_6629" and "pkd_6622" in masks:
        masks["pkd_6629_without_6622"] = masks["pkd_6629"] & ~masks["pkd_6622"]
        masks["pkd_6629_and_6622"] = masks["pkd_6629"] & masks["pkd_6622"]
    names = [n for n in (segment, "pkd_6629_without_6622", "pkd_6629_and_6622", "rest") if n in masks]
    parts = []
    for name in names:
        d = prepare_durations(firms[masks[name]], snapshot, base)
        d = d[d["start_date"] + pd.DateOffset(months=int(hi)) <= snap].copy()
        d["start_year"] = d["start_date"].dt.year
        m = d["duration_years"] * 12
        d["alive_9m"] = _alive_at(d, 9)
        d["alive_13m"] = _alive_at(d, hi)
        d["closed_in_window"] = (d["event"] == 1) & (m >= lo) & (m < hi)
        g = d.groupby("start_year").agg(n=("event", "size"), alive_9m=("alive_9m", "mean"),
                                        alive_13m=("alive_13m", "mean"),
                                        closed_in_window=("closed_in_window", "mean"))
        g["drop_9m_13m_pp"] = (g["alive_9m"] - g["alive_13m"]) * 100
        g.insert(0, "segment", name)
        parts.append(g.reset_index())
    return pd.concat(parts, ignore_index=True)
