"""Stage 1 — business survival (Kaplan–Meier) by industry.

Definitions (see docs/methodology_stage1.md):
* origin   = start_date (dataRozpoczecia)
* event    = business ended: end_date (dataZakonczenia, else dataWykreslenia) is set
* censored = still registered (AKTYWNY / ZAWIESZONY / WYLACZNIE_W_FORMIE_SPOLKI) at snapshot date
* excluded = OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI, missing/invalid dates, start outside `date_range`

Every function is parametrised (pkd filter, area filter, date range, grouping column) so phase 2
deep dives re-use it unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter

DAYS_PER_YEAR = 365.25
EXCLUDED_STATUSES = {"OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI"}


@dataclass(frozen=True)
class SurvivalParams:
    date_range: tuple[str, str] = ("2012-01-01", "2025-12-31")  # start-date window (see methodology: left truncation)
    horizons: tuple[int, ...] = (1, 3, 5)  # years
    group_col: str = "pkd2025_division"
    pkd_codes: Sequence[str] | None = None  # PKD 2025 prefixes on pkd2025_main, e.g. ["56", "9621"]
    area_only: bool = True  # keep only records whose TERC matches the study area
    suspension_as_exit: bool = False  # sensitivity: treat a current suspension as the end of the business
    min_n: int = 100  # groups smaller than this are reported but flagged as unreliable
    pkd_year: int | None = None  # sensitivity: keep only records whose main PKD was declared in this version (2007/2025)


def prepare_durations(df: pd.DataFrame, snapshot_date: str | pd.Timestamp, p: SurvivalParams) -> pd.DataFrame:
    """Add `duration_years` and `event` columns; drop records that cannot enter the analysis."""
    snap = pd.Timestamp(snapshot_date)
    d = df.copy()
    if p.area_only and "in_area" in d:
        d = d[d["in_area"].astype(bool)]
    d = d[~d["status"].isin(EXCLUDED_STATUSES)]
    d = d[d["start_date"].notna()]
    lo, hi = (pd.Timestamp(x) for x in p.date_range)
    d = d[(d["start_date"] >= lo) & (d["start_date"] <= min(hi, snap))]
    if p.pkd_codes:
        prefixes = tuple(str(c).replace(".", "") for c in p.pkd_codes)
        d = d[d["pkd2025_main"].fillna("").str.startswith(prefixes)]
    if p.pkd_year is not None:
        d = d[pd.to_numeric(d["pkd_year"], errors="coerce") == p.pkd_year]

    end = d["end_date"]
    if p.suspension_as_exit and "suspension_date" in d:
        suspended_now = d["status"].eq("ZAWIESZONY") & d["suspension_date"].notna()
        end = end.where(~suspended_now | end.notna(), d["suspension_date"])
    event = end.notna() & (end <= snap)
    stop = end.where(event, snap)
    d["event"] = event.astype(int)
    d["duration_years"] = (stop - d["start_date"]).dt.days / DAYS_PER_YEAR
    # Same-day closures get a tiny positive duration; negative durations are data errors.
    d = d[d["duration_years"] >= 0]
    d.loc[d["duration_years"] == 0, "duration_years"] = 1 / DAYS_PER_YEAR
    return d


def _km_at(durations: pd.Series, events: pd.Series, horizons: Iterable[int]) -> dict:
    kmf = KaplanMeierFitter()
    kmf.fit(durations, events)
    ci = kmf.confidence_interval_survival_function_
    max_t = float(durations.max()) if len(durations) else 0.0
    out: dict = {}
    for h in horizons:
        at_risk = int((durations >= h).sum())
        if h > max_t or at_risk == 0:
            out[f"surv_{h}y"] = np.nan
            out[f"surv_{h}y_lo"] = np.nan
            out[f"surv_{h}y_hi"] = np.nan
        else:
            out[f"surv_{h}y"] = float(kmf.predict(h))
            idx = ci.index.searchsorted(h, side="right") - 1
            out[f"surv_{h}y_lo"] = float(ci.iloc[max(idx, 0), 0])
            out[f"surv_{h}y_hi"] = float(ci.iloc[max(idx, 0), 1])
        out[f"at_risk_{h}y"] = at_risk
    out["median_survival_years"] = float(kmf.median_survival_time_) if np.isfinite(kmf.median_survival_time_) else np.nan
    return out


def survival_table(prepared: pd.DataFrame, p: SurvivalParams, label_map: dict | None = None) -> pd.DataFrame:
    """KM survival at each horizon, per group plus an 'ALL' row."""
    rows = []
    groups = [("ALL", prepared)] + [(g, sub) for g, sub in prepared.groupby(p.group_col, dropna=True)]
    for g, sub in groups:
        if sub.empty:
            continue
        row = {
            "group": g,
            "n": len(sub),
            "events": int(sub["event"].sum()),
            **_km_at(sub["duration_years"], sub["event"], p.horizons),
        }
        rows.append(row)
    res = pd.DataFrame(rows)
    res["reliable"] = res["n"] >= p.min_n
    if label_map:
        res["label"] = res["group"].map(label_map).fillna(res["group"])
    res.insert(0, "group_col", p.group_col)
    return res.sort_values(["group"], key=lambda s: s.eq("ALL").map({True: 0, False: 1}), kind="stable").reset_index(drop=True)


def cohort_survival(prepared: pd.DataFrame, snapshot_date: str | pd.Timestamp, horizon: int, by: str = "start_year") -> pd.DataFrame:
    """Simple cross-check: share of each start cohort still running `horizon` years later.

    Only cohorts fully observable for `horizon` years are returned (no censoring needed).
    """
    snap = pd.Timestamp(snapshot_date)
    d = prepared.copy()
    d["start_year"] = d["start_date"].dt.year
    observable = d["start_date"] + pd.DateOffset(years=horizon) <= snap
    d = d[observable]
    alive = ~((d["event"] == 1) & (d["duration_years"] < horizon))
    return (
        d.assign(alive_at_h=alive)
        .groupby(by)
        .agg(n=("alive_at_h", "size"), alive=("alive_at_h", "sum"))
        .assign(share_alive=lambda x: x["alive"] / x["n"], horizon_years=horizon)
        .reset_index()
    )


def km_curve(prepared: pd.DataFrame, max_years: float = 10, step: float = 0.25) -> pd.DataFrame:
    """KM survival function on a regular grid (for line charts), with 95% CI; NaN beyond the data."""
    kmf = KaplanMeierFitter()
    kmf.fit(prepared["duration_years"], prepared["event"])
    grid = np.arange(0, max_years + step / 2, step)
    ci = kmf.confidence_interval_survival_function_
    max_t = float(prepared["duration_years"].max())
    idx = np.clip(ci.index.searchsorted(grid, side="right") - 1, 0, len(ci) - 1)
    out = pd.DataFrame({
        "t_years": grid,
        "surv": kmf.predict(grid).to_numpy(),
        "lo": ci.iloc[idx, 0].to_numpy(),
        "hi": ci.iloc[idx, 1].to_numpy(),
        "at_risk": [(prepared["duration_years"] >= g).sum() for g in grid],
    })
    out.loc[out["t_years"] > max_t, ["surv", "lo", "hi"]] = np.nan
    return out
