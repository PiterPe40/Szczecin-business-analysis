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

import numpy as np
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


# --------------------------------------------------------------------------- month-12 cliff: hypothesis tests
# "grant" (12-month obligation to keep the business open after a start-up grant) predicts the cliff in
# many unrelated industries, a share of firms continuing after month 12 and a grant-calendar start
# pattern; a "cooperation programme" (fixed-term contract requiring a sole proprietorship) predicts one
# template of PKD codes, (almost) everyone closing at the end of the term and calendar-aligned dates.

def cliff_groups(firms: pd.DataFrame) -> dict[str, pd.Series]:
    """Comparison used in the tests: firms declaring 66.29 but not 66.22 vs firms with none of 66.29/66.22/68.31."""
    m = segment_masks(firms)
    return {"pkd_6629_without_6622": m["pkd_6629"] & ~m["pkd_6622"], "rest": m["rest"]}


def start_month_distribution(firms: pd.DataFrame, snapshot: str, base: SurvivalParams,
                             groups: dict[str, pd.Series] | None = None,
                             years: tuple[int, int] | None = None) -> pd.DataFrame:
    """Share of starts by calendar month, per group; `share_start_day1` = share started on the 1st (per group)."""
    groups = groups if groups is not None else cliff_groups(firms)
    parts = []
    for name, mask in groups.items():
        d = prepare_durations(firms[mask], snapshot, base)
        if years:
            d = d[d["start_date"].dt.year.between(*years)]
        t = (d["start_date"].dt.month.value_counts().reindex(range(1, 13), fill_value=0)
             .rename_axis("start_month").reset_index(name="n"))
        t["share"] = t["n"] / t["n"].sum()
        t.insert(0, "group", name)
        t["share_start_day1"] = float((d["start_date"].dt.day == 1).mean())
        t["years"] = f"{years[0]}-{years[1]}" if years else "all"
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def closure_day_histogram(firms: pd.DataFrame, snapshot: str, base: SurvivalParams,
                          groups: dict[str, pd.Series] | None = None,
                          days: tuple[int, int] = (330, 420)) -> pd.DataFrame:
    """Closures by exact number of days from start to end date (every day in `days`, inclusive)."""
    groups = groups if groups is not None else cliff_groups(firms)
    lo, hi = days
    parts = []
    for name, mask in groups.items():
        d = prepare_durations(firms[mask], snapshot, base)
        closed = d[d["event"] == 1]
        n_days = (closed["end_date"] - closed["start_date"]).dt.days
        t = n_days.value_counts().reindex(range(lo, hi + 1), fill_value=0).rename_axis("days").reset_index(name="closures")
        t.insert(0, "group", name)
        t["share_of_group_closures"] = t["closures"] / max(len(closed), 1)
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def code_set_scan(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, min_n: int = 30,
                  window_months: tuple[float, float] = (11, 13)) -> pd.DataFrame:
    """Every exact set of declared PKD codes with >= min_n firms: KM drop 9→13 months, closures in the window.

    Sorted by the drop, descending. Only aggregates of >= min_n firms are returned.
    """
    from lifelines import KaplanMeierFitter

    lo, hi = window_months
    d = prepare_durations(firms, snapshot, base)
    d["code_set"] = d["pkd_all"].map(lambda a: "+".join(sorted(a)) if a is not None else "")
    counts = d["code_set"].value_counts()
    rows = []
    for cs in counts[counts >= min_n].index:
        x = d[d["code_set"] == cs]
        kmf = KaplanMeierFitter().fit(x["duration_years"], x["event"])
        closed = x[x["event"] == 1]
        months = closed["duration_years"] * 12
        n_days = (closed["end_date"] - closed["start_date"]).dt.days
        rows.append({
            "code_set": cs,
            "n_codes": cs.count("+") + 1 if cs else 0,
            "n": len(x),
            "closures": len(closed),
            "share_closed": len(closed) / len(x),
            "drop_9m_13m_pp": float(kmf.predict(9 / 12) - kmf.predict(13 / 12)) * 100,
            "closures_share_months_11_13": float(((months >= lo) & (months < hi)).mean()) if len(closed) else float("nan"),
            "closures_share_days_364_365": float(n_days.between(364, 365).mean()) if len(closed) else float("nan"),
            "share_start_day1": float((x["start_date"].dt.day == 1).mean()),
            "first_start_year": int(x["start_date"].dt.year.min()),
            "last_start_year": int(x["start_date"].dt.year.max()),
            "has_6629": "6629Z" in cs.split("+"),
        })
    return pd.DataFrame(rows).sort_values("drop_9m_13m_pp", ascending=False, ignore_index=True)


def template_code_sets(scan: pd.DataFrame, min_window_share: float = 0.5) -> list[str]:
    """Code sets from `code_set_scan` that form the 66.29 template: declare 66.29 and have at least
    `min_window_share` of their closures in months 11–13 (three sets in the 2026-12-07 snapshot)."""
    t = scan[scan["has_6629"] & (scan["closures_share_months_11_13"] >= min_window_share)]
    return t["code_set"].tolist()


def closure_day_bins(firms: pd.DataFrame, snapshot: str, base: SurvivalParams, code_sets: list[str],
                     days: tuple[int, int] = (330, 420), width: int = 5) -> pd.DataFrame:
    """Closures by days from start to end, in `width`-day bins (lo, lo + width], template vs all other closures.

    `share` = closures in the bin / all closures of the group (any duration), so panels compare shapes.
    Also returns per-group context: firms, closures, share started on the 1st of a month.
    """
    d = prepare_durations(firms, snapshot, base)
    cs = d["pkd_all"].map(lambda a: "+".join(sorted(a)) if a is not None else "")
    is_t = cs.isin(code_sets)
    lo, hi = days
    edges = list(range(lo, hi + 1, width))
    parts = []
    for name, mask in (("template_6629", is_t), ("other_closed", ~is_t)):
        g = d[mask]
        closed = g[g["event"] == 1]
        n_days = (closed["end_date"] - closed["start_date"]).dt.days
        cnt = pd.cut(n_days, edges, right=True).value_counts(sort=False)
        t = pd.DataFrame({"bin_from": [i.left + 1 for i in cnt.index], "bin_to": [i.right for i in cnt.index],
                          "closures": cnt.to_numpy()})
        t["share"] = t["closures"] / max(len(closed), 1)
        t.insert(0, "group", name)
        t["group_firms"] = len(g)
        t["group_closures"] = len(closed)
        t["group_share_start_day1"] = float((g["start_date"].dt.day == 1).mean())
        t["set_min_share_start_day1"] = float(g.groupby(cs[mask])["start_date"].apply(lambda s: (s.dt.day == 1).mean()).min()) \
            if name == "template_6629" else np.nan
        t["set_max_share_start_day1"] = float(g.groupby(cs[mask])["start_date"].apply(lambda s: (s.dt.day == 1).mean()).max()) \
            if name == "template_6629" else np.nan
        parts.append(t)
    return pd.concat(parts, ignore_index=True)
