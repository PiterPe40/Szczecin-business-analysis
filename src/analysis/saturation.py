"""Stage 2 — market saturation: living businesses per 1,000 residents, by industry and city.

Definitions (docs/methodology_stage2.md):
* numerator   = sole proprietorships in the CEIDG report with status in `statuses` (default: active only),
                grouped by `group_col` (PKD 2025 main code level)
* denominator = residents of the city (GUS BDL var 72305, latest year)
* peers       = population-weighted density of the comparison cities: sum(firms) / sum(population)
* gap_firms   = peer density × focus population / 1000 − focus firms
                (> 0: the focus city has fewer such businesses than its peers would suggest)

Parametrised on areas, statuses, grouping column and pkd filter so phase 2 can re-run it per niche.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SaturationParams:
    focus: str = "szczecin"
    peers: tuple[str, ...] = ("poznan", "gdansk")
    group_col: str = "pkd2025_division"
    statuses: tuple[str, ...] = ("AKTYWNY",)
    pkd_codes: Sequence[str] | None = None  # PKD 2025 prefixes on pkd2025_main
    min_firms: int = 30  # every city needs at least this many firms in a group for it to be "reliable"
    per: int = 1000
    gap_threshold: float = 0.8  # ratio focus / peers below this → under-represented
    excess_threshold: float = 1.25  # ratio above this → over-represented
    areas: tuple[str, ...] = field(default=())
    pkd_year: str | None = None  # restrict to firms coded in one PKD version ("2007" / "2025")
    robust_min_firms: int = 15  # per city, within each PKD-version subset

    def all_areas(self) -> tuple[str, ...]:
        return self.areas or (self.focus, *self.peers)


def filter_firms(firms: pd.DataFrame, p: SaturationParams) -> pd.DataFrame:
    d = firms[firms["area"].isin(p.all_areas()) & firms["status"].isin(p.statuses)]
    if p.pkd_codes:
        prefixes = tuple(str(c).replace(".", "") for c in p.pkd_codes)
        d = d[d["pkd2025_main"].fillna("").str.startswith(prefixes)]
    if p.pkd_year is not None:
        d = d[d["pkd_year"].astype(str) == p.pkd_year]
    return d


def density_long(firms: pd.DataFrame, population: pd.DataFrame, p: SaturationParams) -> pd.DataFrame:
    """One row per (area, group): firms, population, firms per `per` residents. Includes an ALL row."""
    d = filter_firms(firms, p)
    counts = d.groupby(["area", p.group_col], dropna=True).size().rename("firms").reset_index()
    counts = counts.rename(columns={p.group_col: "group"})
    totals = d.groupby("area").size().rename("firms").reset_index().assign(group="ALL")
    # complete grid: a city with zero firms in a group must show 0, not be missing
    groups = counts["group"].unique()
    grid = pd.MultiIndex.from_product([list(p.all_areas()), groups], names=["area", "group"]).to_frame(index=False)
    counts = grid.merge(counts, on=["area", "group"], how="left").fillna({"firms": 0})
    out = pd.concat([totals, counts], ignore_index=True).merge(population[["area", "population"]], on="area")
    out["firms"] = out["firms"].astype(int)
    out["per_1000"] = out["firms"] / out["population"] * p.per
    out.insert(0, "group_col", p.group_col)
    return out


def compare(long: pd.DataFrame, p: SaturationParams, labels: dict | None = None) -> pd.DataFrame:
    """Wide table: focus vs each peer and the pooled peers; ratio, gap in firms, flags."""
    w_f = long.pivot(index="group", columns="area", values="firms")
    w_d = long.pivot(index="group", columns="area", values="per_1000")
    pop = long.drop_duplicates("area").set_index("area")["population"]
    out = pd.DataFrame(index=w_f.index)
    for a in p.all_areas():
        out[f"firms_{a}"] = w_f[a].astype(int)
        out[f"per1000_{a}"] = w_d[a]
    peer_firms = w_f[list(p.peers)].sum(axis=1)
    peer_pop = pop[list(p.peers)].sum()
    out["per1000_peers"] = peer_firms / peer_pop * p.per
    out["ratio_vs_peers"] = out[f"per1000_{p.focus}"] / out["per1000_peers"].replace(0, np.nan)
    out["gap_firms"] = out["per1000_peers"] * pop[p.focus] / p.per - out[f"firms_{p.focus}"]
    out["peers_agree"] = np.sign(w_d[list(p.peers)].sub(w_d[p.focus], axis=0)).nunique(axis=1).eq(1)
    out["reliable"] = w_f[list(p.all_areas())].min(axis=1) >= p.min_firms
    out["flag"] = np.select(
        [out["reliable"] & out["peers_agree"] & (out["ratio_vs_peers"] < p.gap_threshold),
         out["reliable"] & out["peers_agree"] & (out["ratio_vs_peers"] > p.excess_threshold)],
        ["under", "over"], default="",
    )
    out = out.reset_index()
    if labels:
        out["label"] = out["group"].map(labels).fillna(out["group"])
    out.insert(0, "group_col", p.group_col)
    is_all = out["group"].eq("ALL")
    return pd.concat([out[is_all], out[~is_all].sort_values("ratio_vs_peers")], ignore_index=True)


def robustness(firms: pd.DataFrame, population: pd.DataFrame, p: SaturationParams) -> pd.DataFrame:
    """Re-run the comparison separately on PKD-2007-coded and PKD-2025-coded firms.

    Within each subset every city is coded (and mapped) the same way, so a gap caused by the PKD
    2007→2025 key (1:n splits sent to one primary target) cannot appear in both. A flag is `robust`
    when both subsets are large enough and point in the same direction as the main result.
    """
    from dataclasses import replace

    parts = {}
    for year in ("2007", "2025"):
        q = replace(p, pkd_year=year)
        t = compare(density_long(firms, population, q), q).set_index("group")
        mins = t[[f"firms_{a}" for a in p.all_areas()]].min(axis=1)
        parts[year] = pd.DataFrame({f"ratio_{year}": t["ratio_vs_peers"], f"min_firms_{year}": mins})
    out = parts["2007"].join(parts["2025"], how="outer")
    return out.reset_index()


def apply_robustness(table: pd.DataFrame, rob: pd.DataFrame, p: SaturationParams) -> pd.DataFrame:
    t = table.merge(rob, on="group", how="left")
    big = (t["min_firms_2007"].fillna(0) >= p.robust_min_firms) & (t["min_firms_2025"].fillna(0) >= p.robust_min_firms)
    same_under = (t["ratio_2007"] < 1) & (t["ratio_2025"] < 1)
    same_over = (t["ratio_2007"] > 1) & (t["ratio_2025"] > 1)
    t["robust"] = big & np.where(t["flag"].eq("under"), same_under, np.where(t["flag"].eq("over"), same_over, False))
    t["flag_raw"] = t["flag"]
    t["flag"] = t["flag"].where(t["robust"], "")
    return t
