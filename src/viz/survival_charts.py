"""Charts for stage 1 posts: English labels, one thesis per chart, source in footer, phone-readable.

Palette: reference data-viz palette, light mode — slot 1 blue, slot 2 orange (orange is < 3:1 on white,
so every orange mark carries a visible direct label). Grey is de-emphasis, never a series.
"""
from __future__ import annotations

import math
import re
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

FIGSIZE = (10.8, 13.5)  # 1080x1350 px at dpi=100
DPI = 100
BLUE = "#257de0"     # series slot 1
ORANGE = "#f47230"   # series slot 2
AQUA = "#00b894"     # series slot 3
MUTED_LINE = "#9c9c9c"  # baseline series drawn as de-emphasised context
MUTED = "#d2d2d2"    # de-emphasised marks
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "text.color": TEXT,
    "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2,
    "ytick.color": TEXT,
    "axes.edgecolor": GRID,
})


def _clean_label(s: str) -> str:
    """'47 Retail trade (incl. vehicles)' → 'Retail trade' (division numbers mean nothing to readers)."""
    s = re.sub(r"\s*\(.*?\)", "", str(s))
    return re.sub(r"^\d{2}\s+", "", s).strip()


TITLE_WIDTH = 36  # characters per title line at 30pt bold (Polish diacritics run wide)


def _repel(ys: list[float], min_gap: list[float], lo: float = 0, hi: float = 100) -> list[float]:
    """Spread label y positions (data units) so neighbours are at least min_gap apart; keeps order."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for k in range(1, len(order)):
        a, b = order[k - 1], order[k]
        need = (min_gap[a] + min_gap[b]) / 2
        if out[b] - out[a] < need:
            out[b] = out[a] + need
    over = max(0.0, out[order[-1]] + min_gap[order[-1]] / 2 - hi) if order else 0.0
    return [max(lo, y - over) for y in out]


def _frame(fig, title: str, subtitle: str, source: str, note: str | None = None) -> None:
    fig.text(0.04, 0.975, textwrap.fill(title, TITLE_WIDTH), fontsize=30, fontweight="bold", ha="left", va="top",
             linespacing=1.15)
    n_title_lines = len(textwrap.wrap(title, TITLE_WIDTH))
    y_sub = 0.975 - 0.037 * n_title_lines - 0.012
    fig.text(0.04, y_sub, textwrap.fill(subtitle, 72), fontsize=17, color=TEXT_2, ha="left", va="top",
             linespacing=1.3)
    footer = source if not note else f"{note}\n{source}"
    fig.text(0.04, 0.018, "\n".join(textwrap.fill(p, 105) for p in footer.split("\n")), fontsize=12,
             color=TEXT_2, ha="left", va="bottom", linespacing=1.35)


def _style_axes(ax, grid_axis: str) -> None:
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=1, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def survival_bar_chart(
    table: pd.DataFrame,
    horizon: int,
    out_path: Path,
    title: str,
    subtitle: str,
    source: str,
    top_n: int = 15,
    highlight_top: int = 4,
    highlight_bottom: int = 4,
    note: str | None = None,
    labels: dict[str, str] | None = None,
    xlabel: str | None = None,
    avg_label: str = "Szczecin average {v}",
) -> Path:
    """Ranked horizontal bars: share still operating after `horizon` years. Top = blue, bottom = orange.

    `labels` maps group → display name (language-specific); without it the table's `label` column is cleaned.
    `avg_label` is a template with `{v}` for the overall value.
    """
    col = f"surv_{horizon}y"
    t = table[(table["group"] != "ALL") & table["reliable"] & table[col].notna()].copy()
    t = t.nlargest(top_n, "n").sort_values(col).reset_index(drop=True)
    overall = table.loc[table["group"] == "ALL", col].iloc[0]
    if labels:
        names = t["group"].map(labels).fillna(t["group"].astype(str))
    else:
        names = (t["label"] if "label" in t else t["group"].astype(str)).map(_clean_label)

    n = len(t)
    colors = [ORANGE if i < highlight_bottom else BLUE if i >= n - highlight_top else MUTED for i in range(n)]
    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    ax = fig.add_axes((0.40, 0.175, 0.52, 0.61))
    ax.barh(range(n), t[col] * 100, color=colors, height=0.68)
    ax.set_yticks(range(n), names, fontsize=17)
    ax.axvline(overall * 100, color=TEXT, linewidth=1.5, zorder=3)
    ax.text(overall * 100 + 1.0, n - 0.3, avg_label.format(v=f"{overall:.0%}"), fontsize=15, ha="left",
            va="bottom", color=TEXT, bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none"))
    for y, v in enumerate(t[col]):
        ax.text(v * 100 + 1.0, y, f"{v:.0%}", va="center", fontsize=16, fontweight="bold", color=TEXT,
                bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none"), zorder=4)
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.6, n + 0.2)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"], fontsize=14)
    xlabel = xlabel or f"Still operating after {horizon} year{'s' if horizon != 1 else ''}"
    ax.set_xlabel(xlabel, fontsize=15, labelpad=10)
    _style_axes(ax, "x")
    _frame(fig, title, subtitle, source, note)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def cohort_trend_chart(c1: pd.DataFrame, c3: pd.DataFrame, out_path: Path, title: str, subtitle: str,
                       source: str, note: str | None = None,
                       series_names: tuple[str, str] = ("After 1 year", "After 3 years"),
                       xlabel: str = "Year the business started") -> Path:
    """Two lines by start year: share alive after 1 year (blue) and after 3 years (orange)."""
    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    ax = fig.add_axes((0.10, 0.17, 0.72, 0.58))
    for df, color, name in [(c1, BLUE, series_names[0]), (c3, ORANGE, series_names[1])]:
        x, y = df["start_year"], df["share_alive"] * 100
        ax.plot(x, y, color=color, linewidth=2.5, marker="o", markersize=8, markeredgecolor="white",
                markeredgewidth=2, label=name, zorder=3)
        ax.text(x.iloc[-1] + 0.35, y.iloc[-1], f"{name}\n{y.iloc[-1]:.0f}%", color=TEXT, fontsize=15,
                va="center", fontweight="bold")
    ax.set_ylim(60, 100)
    ax.set_yticks(range(60, 101, 10), [f"{v}%" for v in range(60, 101, 10)], fontsize=14)
    years = sorted(set(c1["start_year"]))
    ax.set_xticks(years[::2], [str(y) for y in years[::2]], fontsize=14)
    ax.set_xlim(years[0] - 1, years[-1] + 0.6)
    ax.set_xlabel(xlabel, fontsize=15, labelpad=10)
    ax.legend(loc="lower left", frameon=False, fontsize=14, ncol=2)
    _style_axes(ax, "y")
    _frame(fig, title, subtitle, source, note)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def km_curves_chart(curves: pd.DataFrame, segments: dict[str, tuple[str, str]], out_path: Path, title: str,
                    subtitle: str, source: str, mark_years: tuple[int, ...] = (1, 3, 5), note: str | None = None,
                    xlabel: str = "Years since the business started", ylabel: str = "Still operating",
                    steps: bool = False, xmax: float | None = None, label_width: int = 14) -> Path:
    """KM curves per segment. `segments` maps segment id → (display name, colour).

    steps=True draws the exact KM step function (`curves` = one row per event time, see
    sensitivity.km_step_curves); otherwise a smooth line through a regular grid.
    """
    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    ax = fig.add_axes((0.10, 0.17, 0.66, 0.58))
    marks: dict[int, list[tuple[float, str]]] = {h: [] for h in mark_years}
    ends: list[tuple[float, float, str]] = []
    for seg, (name, color) in segments.items():
        c = curves[curves["segment"] == seg].dropna(subset=["surv"])
        if xmax is not None:
            c = c[c["t_years"] <= xmax]
        if steps:
            ax.fill_between(c["t_years"], c["lo"] * 100, c["hi"] * 100, color=color, alpha=0.12, linewidth=0,
                            step="post")
            ax.step(c["t_years"], c["surv"] * 100, where="post", color=color, linewidth=2.2, label=name, zorder=3)
        else:
            ax.fill_between(c["t_years"], c["lo"] * 100, c["hi"] * 100, color=color, alpha=0.12, linewidth=0)
            ax.plot(c["t_years"], c["surv"] * 100, color=color, linewidth=2.5, label=name, zorder=3)
        for h in mark_years:
            if steps:  # value of the step function at h = last estimate at or before h
                v = c.loc[c["t_years"] <= h, "surv"].iloc[-1] * 100
            else:
                v = c.loc[(c["t_years"] - h).abs().idxmin(), "surv"] * 100
            ax.plot([h], [v], "o", color=color, markersize=9, markeredgecolor="white", markeredgewidth=2, zorder=4)
            marks[h].append((v, f"{v:.0f}%"))
        last = c.iloc[-1]
        ends.append((last["t_years"], last["surv"] * 100, textwrap.fill(name, label_width, break_long_words=False)))
    for h, vals in marks.items():  # value labels next to the markers, spread apart when close
        ys = _repel([v + 2.2 for v, _ in vals], [3.6] * len(vals))
        for (_, txt), y in zip(vals, ys):
            ax.text(h + 0.15, y, txt, fontsize=15, fontweight="bold", color=TEXT, zorder=5, va="center")
    ys = _repel([y for _, y, _ in ends], [3.3 * (t.count(chr(10)) + 1) + 1.2 for _, _, t in ends])
    for (x, _, txt), y in zip(ends, ys):
        ax.text(x + 0.2, y, txt, color=TEXT, fontsize=15,
                va="center", fontweight="bold", linespacing=1.1, clip_on=False)
    ax.set_ylim(0, 102)
    ax.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)], fontsize=14)
    tmax = xmax if xmax is not None else curves["t_years"].max()
    ax.set_xlim(0, tmax)
    ticks = list(range(0, int(tmax) + 1))
    ax.set_xticks(ticks, [str(t) for t in ticks], fontsize=14)
    ax.set_xlabel(xlabel, fontsize=15, labelpad=10)
    ax.set_ylabel(ylabel, fontsize=15)
    ax.legend(loc="lower left", frameon=False, fontsize=14)
    _style_axes(ax, "y")
    _frame(fig, title, subtitle, source, note)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def hazard_chart(series: dict[str, tuple[pd.DataFrame, str, float]], out_path: Path, title: str, subtitle: str,
                 source: str, bands: list[tuple[int, int, str, bool]], xlabel: str, ylabel: str,
                 months: tuple[int, int] = (2, 48), note: str | None = None, decimal_comma: bool = False) -> Path:
    """Monthly closure hazard by month of life (life tables from anomalies.life_table).

    `series` maps display name → (life table, colour, line width); `bands` = (from, to, label, highlight).
    """
    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    ax = fig.add_axes((0.10, 0.17, 0.66, 0.58))
    lo, hi = months
    ymax = 0.0
    ends = []
    for name, (lt, color, lw) in series.items():
        t = lt[(lt["month"] >= lo) & (lt["month"] <= hi)]
        y = t["hazard"] * 100
        ymax = max(ymax, float(y.max()))
        ax.plot(t["month"], y, color=color, linewidth=lw, zorder=3, marker="o" if lw > 2 else None,
                markersize=4 if lw > 2 else 0)
        ends.append((float(t["month"].iloc[-1]), float(y.iloc[-4:].mean()), name, color))
    top = ymax * 1.18
    for a, b, label, strong in bands:
        ax.axvspan(a - 0.5, b + 0.5, color=ORANGE if strong else MUTED, alpha=0.18 if strong else 0.35,
                   linewidth=0, zorder=1)
        ax.text((a + b) / 2, top * 0.985, textwrap.fill(label, 18, break_long_words=False), ha="center", va="top",
                fontsize=13, color=TEXT if strong else TEXT_2, fontweight="bold" if strong else "normal",
                linespacing=1.1, zorder=5,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 2, "alpha": 0.85})
    wrapped = [textwrap.fill(name, 14, break_long_words=False) for _, _, name, _ in ends]
    line_h = top / 26  # one 15pt text line in data units (axes ~780 px tall)
    ys = _repel([y for _, y, _, _ in ends], [line_h * (t.count(chr(10)) + 1) + line_h * 0.6 for t in wrapped],
                lo=0, hi=top)
    for (x, _, _, color), y, txt in zip(ends, ys, wrapped):
        ax.text(x + 0.8, y, txt, color=TEXT, fontsize=15,
                fontweight="bold", va="center", linespacing=1.1, clip_on=False)
    ax.set_ylim(0, top)
    ax.set_xlim(lo - 0.5, hi + 0.5)
    ticks = [t for t in (6, 12, 18, 24, 30, 36, 42, 48) if lo <= t <= hi]
    ax.set_xticks(ticks, [str(t) for t in ticks], fontsize=14)
    yt = [v / 2 for v in range(0, int(top * 2) + 1)]
    ax.set_yticks(yt, [f"{v:.1f}%".replace(".", ",") if decimal_comma else f"{v:.1f}%" for v in yt], fontsize=14)
    ax.set_xlabel(xlabel, fontsize=15, labelpad=10)
    ax.set_ylabel(ylabel, fontsize=15)
    _style_axes(ax, "y")
    _frame(fig, title, subtitle, source, note)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def two_panel_histogram(bins: pd.DataFrame, panels: list[tuple[str, str, str]], out_path: Path, title: str,
                        subtitle: str, source: str, xlabel: str, ylabel: str, vline: tuple[float, str],
                        decimal_comma: bool = False) -> Path:
    """Stacked panels with a shared x axis; `bins` long format (group, bin_from, bin_to, share).

    `panels` = (group id, panel title, colour). Each panel has its own y scale (shares within the group);
    the tallest bar of each panel carries its value.
    """
    def pct(v: float, nd: int) -> str:
        s = f"{v * 100:.{nd}f}%"
        return s.replace(".", ",") if decimal_comma else s

    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    boxes = [(0.11, 0.475, 0.82, 0.235), (0.11, 0.165, 0.82, 0.235)]
    x0, x1 = bins["bin_from"].min() - 0.5, bins["bin_to"].max() + 0.5
    axes = []
    for (gid, ptitle, color), box in zip(panels, boxes):
        ax = fig.add_axes(box)
        b = bins[bins["group"] == gid]
        width = (b["bin_to"] - b["bin_from"] + 1).to_numpy()
        ax.bar(b["bin_from"] - 0.5, b["share"], width=width * 0.92, align="edge", color=color, zorder=3)
        top = float(b["share"].max())
        ax.set_ylim(0, top * 1.22)
        nd = 0 if top >= 0.1 else 1 if top >= 0.01 else 2
        step = _nice_step(top * 1.22)
        ticks = [i * step for i in range(int(top * 1.22 / step) + 1)]
        ax.set_yticks(ticks, [pct(t, nd if nd else 0) for t in ticks], fontsize=13)
        m = b.loc[b["share"].idxmax()]
        label = pct(m["share"], max(nd, 1))
        if m["bin_from"] - 0.5 <= vline[0] <= m["bin_to"] + 0.5:  # keep the value clear of the reference line
            ax.text(vline[0] - 1.2, m["share"] + top * 0.03, label, ha="right", va="bottom", fontsize=15,
                    fontweight="bold", color=TEXT, zorder=5)
        else:
            ax.text((m["bin_from"] + m["bin_to"]) / 2, m["share"] + top * 0.03, label, ha="center", va="bottom",
                    fontsize=15, fontweight="bold", color=TEXT, zorder=5)
        ax.axvline(vline[0], color=TEXT, linewidth=1.4, linestyle=(0, (4, 3)), zorder=4)
        ax.set_xlim(x0, x1)
        ax.text(0.0, 1.04, ptitle, transform=ax.transAxes, fontsize=16, fontweight="bold", ha="left", va="bottom")
        _style_axes(ax, "y")
        axes.append(ax)
    ax_top, ax_bot = axes
    ax_top.text(vline[0] + 1.2, ax_top.get_ylim()[1] * 0.97, vline[1], fontsize=14, color=TEXT, va="top", ha="left",
                fontweight="bold")
    ax_top.tick_params(labelbottom=False)
    ticks = list(range(int(math.ceil(x0 / 10) * 10), int(x1) + 1, 10))
    ax_bot.set_xticks(ticks, [str(t) for t in ticks], fontsize=13)
    ax_top.set_xticks(ticks)
    ax_bot.set_xlabel(xlabel, fontsize=15, labelpad=10)
    fig.text(0.025, 0.44, ylabel, rotation=90, fontsize=15, color=TEXT_2, ha="center", va="center")
    _frame(fig, title, subtitle, source)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def _nice_step(span: float, n: int = 4) -> float:
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw:
            return m * mag
    return 10 * mag
