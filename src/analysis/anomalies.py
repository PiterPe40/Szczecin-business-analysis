"""Registration-artefact detection across the whole sample (stage 1 sensitivity).

Criteria were pre-registered in docs/methodology_stage1.md, section "(4) Wykrywanie artefaktów
rejestracji", before this module was run. Summary:

* cluster declared-PKD code sets with greedy leader clustering, Jaccard >= 0.8, keep clusters >= 15 firms;
* per cluster: A share started on the 1st, B share closed (firms observable >= 36 months),
  C peak 24-month registration concentration, D closure spike in any month of life 1..60;
* artefact = D and any of (A, B, C), or A and B and C;
* separately: closure jumps in months 6-7 / 24-25 / 30-31 by division (start-up relief, preferential ZUS);
* division survival ranking with vs without artefact clusters.

All outputs are aggregates (clusters >= 15 firms, divisions). No firm-level membership is written.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from src.analysis.survival import DAYS_PER_YEAR, SurvivalParams, prepare_durations, survival_table

DAYS_PER_MONTH = 30.4375


@dataclass(frozen=True)
class AnomalyParams:
    jaccard: float = 0.8
    min_cluster: int = 15
    max_month: int = 60
    alpha: float = 0.05
    # A — start on the 1st
    day1_min_share: float = 0.6
    # B — closed among firms observable >= observe_months
    observe_months: int = 36
    closed_min_share: float = 0.9
    closed_min_n: int = 10
    # C — registration concentration
    window_months: int = 24
    conc_min_share: float = 0.5
    conc_min_ratio: float = 3.0
    # D — closure spike
    spike_min_closures: int = 5
    spike_min_ratio: float = 3.0
    # month 6 / 24 jumps by division
    jump_windows: tuple[tuple[int, int], ...] = ((6, 7), (24, 25), (30, 31))
    jump_neighbours: int = 3
    jump_min_closures: int = 10
    jump_min_ratio: float = 1.5
    # ranking comparison
    rank_min_delta_pp: float = 2.0
    rank_min_shift: int = 3


# --------------------------------------------------------------------------- clustering

def code_sets(prepared: pd.DataFrame) -> pd.Series:
    return prepared["pkd_all"].map(lambda a: frozenset(a) if a is not None else frozenset())


def cluster_code_sets(sets: pd.Series, threshold: float = 0.8) -> dict[frozenset, int]:
    """Greedy leader clustering of distinct code sets by Jaccard similarity.

    Sets are processed by firm count (desc, ties alphabetically); each joins the first (most frequent)
    leader with J >= threshold, else becomes a leader. Candidate leaders come from a prefix filter
    (AllPairs): codes ordered rarest first, a set S can only reach J >= t with a leader that shares one
    of S's first |S| - ceil(t|S|) + 1 codes, and vice versa — so indexing leader prefixes is exact.
    Returns {code set: cluster id}; cluster id = rank of its leader (0 = most frequent).
    """
    counts = sets.value_counts()
    order = sorted(counts.index, key=lambda s: (-counts[s], "+".join(sorted(s))))
    freq = Counter(c for s in counts.index for c in s)
    rank = {c: (freq[c], c) for c in freq}

    def prefix(s: frozenset) -> list[str]:
        toks = sorted(s, key=rank.__getitem__)
        k = len(toks) - math.ceil(threshold * len(toks) - 1e-9) + 1
        return toks[:max(k, 1)]

    leaders: list[frozenset] = []
    index: dict[str, list[int]] = defaultdict(list)
    assign: dict[frozenset, int] = {}
    for s in order:
        n = len(s)
        best = None
        if n:
            cands = sorted({i for c in prefix(s) for i in index.get(c, ())})
            for i in cands:
                L = leaders[i]
                if not (threshold * n <= len(L) <= n / threshold):
                    continue
                inter = len(s & L)
                if inter / (n + len(L) - inter) >= threshold:
                    best = i
                    break
        if best is None:
            best = len(leaders)
            leaders.append(s)
            for c in prefix(s):
                index[c].append(best)
        assign[s] = best
    return assign


# --------------------------------------------------------------------------- life tables

def month_of_life(prepared: pd.DataFrame) -> pd.Series:
    days = prepared["duration_years"] * DAYS_PER_YEAR
    return np.floor(days.round(6) / DAYS_PER_MONTH).astype(int) + 1


def life_table(prepared: pd.DataFrame, max_month: int = 60) -> pd.DataFrame:
    """Actuarial life table by month of life: at_risk = entering − ½·censored; hazard = closures / at_risk."""
    k = month_of_life(prepared)
    ev = prepared["event"].to_numpy() == 1
    months = np.arange(1, max_month + 1)
    closures = np.bincount(k[ev].clip(upper=max_month + 1), minlength=max_month + 2)[1:max_month + 1]
    censored = np.bincount(k[~ev].clip(upper=max_month + 1), minlength=max_month + 2)[1:max_month + 1]
    entering = np.array([(k >= m).sum() for m in months])
    at_risk = entering - censored / 2
    with np.errstate(divide="ignore", invalid="ignore"):
        hazard = np.where(at_risk > 0, closures / at_risk, np.nan)
    return pd.DataFrame({"month": months, "entering": entering, "closures": closures, "censored": censored,
                         "at_risk": at_risk, "hazard": hazard})


def spike_scan(lt: pd.DataFrame, pop_hazard: pd.Series, alpha: float, min_closures: int = 5,
               min_ratio: float = 3.0) -> pd.DataFrame:
    """Criterion D for every month: expected = at_risk · h_pop · RR(leave-month-out)."""
    E_k = lt["at_risk"].to_numpy() * pop_hazard.to_numpy()
    c = lt["closures"].to_numpy()
    C, E = c.sum(), E_k.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        rr = np.where(E - E_k > 0, (C - c) / (E - E_k), np.nan)
        e = E_k * rr
        ratio = np.where(e > 0, c / e, np.inf)
    p = np.where(e > 0, stats.poisson.sf(c - 1, np.where(e > 0, e, 1)), np.where(c > 0, 0.0, 1.0))
    out = lt[["month", "at_risk", "closures"]].copy()
    out["expected"] = e
    out["ratio"] = ratio
    out["p_value"] = p
    out["spike"] = (c >= min_closures) & (ratio >= min_ratio) & (p < alpha)
    out["share_of_closures"] = c / C if C else np.nan
    return out


# --------------------------------------------------------------------------- cluster metrics

def _month_starts(d: pd.DataFrame) -> pd.Series:
    return d["start_date"].dt.to_period("M")


def cluster_metrics(firms: pd.DataFrame, snapshot: str, base: SurvivalParams = SurvivalParams(),
                    ap: AnomalyParams = AnomalyParams()) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Returns (clusters table, monthly spike detail of flagged clusters, cluster id per prepared row)."""
    d = prepare_durations(firms, snapshot, base)
    snap = pd.Timestamp(snapshot)
    sets = code_sets(d)
    assign = cluster_code_sets(sets, ap.jaccard)
    cid = sets.map(assign)
    sizes = cid.value_counts()
    keep = sizes[sizes >= ap.min_cluster].index
    n_clusters = len(keep)
    alpha_ab = ap.alpha / max(n_clusters, 1)
    alpha_d = ap.alpha / max(n_clusters * ap.max_month, 1)

    pop_lt = life_table(d, ap.max_month)
    pop_day1 = float((d["start_date"].dt.day == 1).mean())
    old = d["start_date"] + pd.DateOffset(months=ap.observe_months) <= snap
    pop_closed = float(d.loc[old, "event"].mean())
    lo, hi = (pd.Period(x, "M") for x in base.date_range)
    all_months = pd.period_range(lo, min(hi, snap.to_period("M")), freq="M")
    pop_starts = _month_starts(d).value_counts().reindex(all_months, fill_value=0)
    pop_roll = pop_starts.rolling(ap.window_months).sum() / pop_starts.sum()

    # leader = the most frequent code set of each cluster (the first one processed)
    set_counts = sets.value_counts()
    keep_set = set(keep)
    leaders: dict[int, frozenset] = {}
    for s_ in sorted(set_counts.index, key=lambda s_: (-set_counts[s_], "+".join(sorted(s_)))):
        c = assign[s_]
        if c in keep_set and c not in leaders:
            leaders[c] = s_

    rows, details = [], []
    for c in keep:
        x = d[cid == c]
        n = len(x)
        # A
        k1 = int((x["start_date"].dt.day == 1).sum())
        p_a = stats.binomtest(k1, n, pop_day1, alternative="greater").pvalue
        a = (k1 / n >= ap.day1_min_share) and p_a < alpha_ab
        # B
        xo = x[old.loc[x.index]]
        n_old, k_closed = len(xo), int(xo["event"].sum())
        p_b = stats.binomtest(k_closed, n_old, pop_closed, alternative="greater").pvalue if n_old else 1.0
        b = n_old >= ap.closed_min_n and k_closed / n_old >= ap.closed_min_share and p_b < alpha_ab
        # C
        st = _month_starts(x).value_counts().reindex(all_months, fill_value=0)
        roll = st.rolling(ap.window_months).sum() / n
        end = roll.idxmax()
        peak = float(roll.max())
        pop_share = float(pop_roll.loc[end])
        conc_ratio = peak / pop_share if pop_share > 0 else np.inf
        cc = peak >= ap.conc_min_share and conc_ratio >= ap.conc_min_ratio
        # D
        sp = spike_scan(life_table(x, ap.max_month), pop_lt["hazard"], alpha_d, ap.spike_min_closures,
                        ap.spike_min_ratio)
        top = sp.sort_values(["p_value", "month"]).iloc[0]
        dd = bool(sp["spike"].any())
        spikes = sp[sp["spike"]]
        artefact = (dd and (a or b or cc)) or (a and b and cc)
        rows.append({
            "cluster_id": int(c),
            "leader_code_set": "+".join(sorted(leaders[c])),
            "n_code_sets": int(sets[cid == c].nunique()),
            "n": n,
            "closures": int(x["event"].sum()),
            "first_start_year": int(x["start_date"].dt.year.min()),
            "last_start_year": int(x["start_date"].dt.year.max()),
            "top_main_division": x["pkd2025_division"].mode().iat[0] if x["pkd2025_division"].notna().any() else None,
            "share_start_day1": k1 / n, "p_a": p_a, "crit_a": a,
            "n_observable_36m": n_old, "share_closed_36m": k_closed / n_old if n_old else np.nan, "p_b": p_b,
            "crit_b": b,
            "peak_24m_share": peak, "peak_24m_end": str(end), "pop_share_same_window": pop_share,
            "conc_ratio": conc_ratio, "crit_c": cc,
            "spike_month": int(top["month"]), "spike_closures": int(top["closures"]),
            "spike_expected": float(top["expected"]), "spike_ratio": float(top["ratio"]),
            "spike_p": float(top["p_value"]), "spike_share_of_closures": float(top["share_of_closures"]),
            "spike_months_all": ",".join(str(int(m)) for m in spikes["month"]),
            "crit_d": dd,
            "n_criteria": int(a) + int(b) + int(cc) + int(dd),
            "artefact": artefact,
        })
        if artefact:
            sp.insert(0, "cluster_id", int(c))
            details.append(sp)
    out = pd.DataFrame(rows).sort_values(["artefact", "n_criteria", "n"], ascending=[False, False, False],
                                         ignore_index=True)
    out.attrs.update(n_clusters=n_clusters, alpha_ab=alpha_ab, alpha_d=alpha_d, pop_day1=pop_day1,
                     pop_closed_36m=pop_closed)
    det = pd.concat(details, ignore_index=True) if details else pd.DataFrame()
    return out, det, cid


# --------------------------------------------------------------------------- month 6 / 24 jumps by division

def window_jumps(firms: pd.DataFrame, snapshot: str, base: SurvivalParams = SurvivalParams(),
                 ap: AnomalyParams = AnomalyParams(), group_col: str = "pkd2025_division") -> pd.DataFrame:
    d = prepare_durations(firms, snapshot, base)
    max_m = max(b for _, b in ap.jump_windows) + ap.jump_neighbours
    groups = [("ALL", d)] + [(g, x) for g, x in d.groupby(group_col, dropna=True)]
    n_tests = (len(groups) - 1) * len(ap.jump_windows)
    alpha = ap.alpha / max(n_tests, 1)
    rows = []
    for g, x in groups:
        lt = life_table(x, max_m).set_index("month")
        for a, b in ap.jump_windows:
            win = lt.loc[a:b]
            nb = pd.concat([lt.loc[a - ap.jump_neighbours:a - 1], lt.loc[b + 1:b + ap.jump_neighbours]])
            h_nb = nb["closures"].sum() / nb["at_risk"].sum() if nb["at_risk"].sum() > 0 else np.nan
            c, r = int(win["closures"].sum()), float(win["at_risk"].sum())
            e = r * h_nb
            p = float(stats.poisson.sf(c - 1, e)) if e > 0 else (0.0 if c else 1.0)
            ratio = c / e if e > 0 else np.inf
            rows.append({"group": g, "life_months": f"{a}-{b}", "n": len(x), "at_risk": r, "closures": c,
                         "expected_from_neighbours": e, "ratio": ratio, "p_value": p,
                         "hazard_window": c / r if r else np.nan, "hazard_neighbours": h_nb,
                         "jump": (g != "ALL" and c >= ap.jump_min_closures and ratio >= ap.jump_min_ratio and p < alpha)
                         or (g == "ALL" and c >= ap.jump_min_closures and ratio >= ap.jump_min_ratio
                             and p < ap.alpha / len(ap.jump_windows))})
    out = pd.DataFrame(rows)
    out.attrs["alpha_division"] = alpha
    return out


# --------------------------------------------------------------------------- ranking with / without artefacts

def ranking_comparison(firms: pd.DataFrame, snapshot: str, artefact_mask: pd.Series,
                       base: SurvivalParams = SurvivalParams(), ap: AnomalyParams = AnomalyParams(),
                       label_map: dict | None = None, horizon: int = 5) -> pd.DataFrame:
    """Division survival with the full sample vs without firms in artefact clusters (mask on prepared rows)."""
    d = prepare_durations(firms, snapshot, base)
    full = survival_table(d, base, label_map)
    clean = survival_table(d[~artefact_mask.reindex(d.index, fill_value=False)], base, label_map)
    col = f"surv_{horizon}y"
    keep = ["group", "n", col, "reliable"] + (["label"] if label_map else [])
    m = full[keep].merge(clean[["group", "n", col, "reliable"]], on="group", how="outer", suffixes=("_full", "_clean"))
    m["n_removed"] = m["n_full"] - m["n_clean"].fillna(0)
    m["delta_pp"] = (m[f"{col}_clean"] - m[f"{col}_full"]) * 100
    ok = (m["group"] != "ALL") & m["reliable_full"].fillna(False).astype(bool) & m["reliable_clean"].fillna(False).astype(bool)
    m.loc[ok, "rank_full"] = m.loc[ok, f"{col}_full"].rank(ascending=False, method="min")
    m.loc[ok, "rank_clean"] = m.loc[ok, f"{col}_clean"].rank(ascending=False, method="min")
    m["rank_shift"] = m["rank_full"] - m["rank_clean"]  # > 0: moves up after cleaning
    m["material_change"] = ok & ((m["delta_pp"].abs() > ap.rank_min_delta_pp) | (m["rank_shift"].abs() >= ap.rank_min_shift))
    return m.sort_values(["material_change", "delta_pp"], ascending=[False, False], key=None, ignore_index=True)


def jump_subclasses(firms: pd.DataFrame, snapshot: str, jumps: pd.DataFrame, base: SurvivalParams = SurvivalParams(),
                    group_col: str = "pkd2025_division", top: int = 5) -> pd.DataFrame:
    """For every flagged division window in `jumps`: closures in that window by PKD 2025 subclass (aggregates)."""
    d = prepare_durations(firms, snapshot, base)
    k = month_of_life(d)
    rows = []
    for _, j in jumps[jumps["jump"] & (jumps["group"] != "ALL")].iterrows():
        a, b = (int(x) for x in j["life_months"].split("-"))
        x = d[(d[group_col] == j["group"]) & (d["event"] == 1) & k.between(a, b)]
        vc = x["pkd2025_main"].value_counts()
        for code, n in vc.head(top).items():
            rows.append({"group": j["group"], "life_months": j["life_months"], "pkd2025_main": code,
                         "closures": int(n), "share_of_window_closures": n / len(x)})
    return pd.DataFrame(rows)

