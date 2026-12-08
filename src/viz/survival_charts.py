"""Charts for stage 1 posts: English labels, one thesis per chart, source in footer, phone-readable.

Palette: reference data-viz palette, light mode — slot 1 blue, slot 2 orange (orange is < 3:1 on white,
so every orange mark carries a visible direct label). Grey is de-emphasis, never a series.
"""
from __future__ import annotations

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


def _frame(fig, title: str, subtitle: str, source: str, note: str | None = None) -> None:
    fig.text(0.04, 0.975, textwrap.fill(title, 40), fontsize=30, fontweight="bold", ha="left", va="top",
             linespacing=1.15)
    n_title_lines = len(textwrap.wrap(title, 40))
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
                    xlabel: str = "Years since the business started", ylabel: str = "Still operating") -> Path:
    """KM curves per segment. `segments` maps segment id → (display name, colour)."""
    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    ax = fig.add_axes((0.10, 0.17, 0.66, 0.58))
    for seg, (name, color) in segments.items():
        c = curves[curves["segment"] == seg].dropna(subset=["surv"])
        ax.fill_between(c["t_years"], c["lo"] * 100, c["hi"] * 100, color=color, alpha=0.12, linewidth=0)
        ax.plot(c["t_years"], c["surv"] * 100, color=color, linewidth=2.5, label=name, zorder=3)
        for h in mark_years:
            v = c.loc[(c["t_years"] - h).abs().idxmin(), "surv"] * 100
            ax.plot([h], [v], "o", color=color, markersize=9, markeredgecolor="white", markeredgewidth=2, zorder=4)
            ax.text(h + 0.15, v + 2.2, f"{v:.0f}%", fontsize=15, fontweight="bold", color=TEXT, zorder=5)
        last = c.iloc[-1]
        ax.text(last["t_years"] + 0.2, last["surv"] * 100, textwrap.fill(name, 14, break_long_words=False), color=TEXT, fontsize=15,
                va="center", fontweight="bold", linespacing=1.1)
    ax.set_ylim(0, 102)
    ax.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)], fontsize=14)
    tmax = curves["t_years"].max()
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
