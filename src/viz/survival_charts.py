"""Charts for stage 1 posts: English labels, one thesis per chart, source in footer, phone-readable."""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

FIGSIZE = (10.8, 13.5)  # 1080x1350 px at dpi=100
DPI = 100
ACCENT = "#1f5aa6"
MUTED = "#b8c4d6"


def survival_bar_chart(
    table: pd.DataFrame,
    horizon: int,
    out_path: Path,
    title: str,
    subtitle: str,
    source: str,
    top_n: int = 15,
    highlight_bottom: int = 5,
) -> Path:
    """Horizontal bars: share of businesses still running after `horizon` years, by group."""
    col = f"surv_{horizon}y"
    t = table[(table["group"] != "ALL") & table["reliable"] & table[col].notna()].copy()
    t = t.nlargest(top_n, "n").sort_values(col)
    overall = table.loc[table["group"] == "ALL", col].iloc[0]
    labels = t["label"] if "label" in t else t["group"].astype(str)

    fig, ax = plt.subplots(figsize=FIGSIZE, dpi=DPI)
    colors = [ACCENT if i < highlight_bottom else MUTED for i in range(len(t))]
    ax.barh(labels, t[col] * 100, color=colors)
    ax.axvline(overall * 100, color="#333", linestyle="--", linewidth=1.5)
    ax.text(overall * 100, len(t) - 0.4, f" all: {overall:.0%}", fontsize=16, va="bottom")
    for y, v in enumerate(t[col]):
        ax.text(v * 100 + 0.8, y, f"{v:.0%}", va="center", fontsize=15)
    ax.set_xlim(0, 105)
    ax.set_xlabel(f"Still operating after {horizon} year{'s' if horizon != 1 else ''} (%)", fontsize=17)
    ax.tick_params(axis="y", labelsize=15)
    ax.tick_params(axis="x", labelsize=14)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.suptitle(title, fontsize=24, fontweight="bold", x=0.02, ha="left", y=0.97)
    fig.text(0.02, 0.935, textwrap.fill(subtitle, 95), fontsize=16, color="#444", ha="left", va="top")
    fig.text(0.02, 0.012, textwrap.fill(source, 120), fontsize=12, color="#666", ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.045, 1, 0.9))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path
