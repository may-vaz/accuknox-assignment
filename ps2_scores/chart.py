"""Bar chart of per-student averages with the class average marked."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: works in CI, containers and servers
import matplotlib.pyplot as plt  # noqa: E402

from ps2_scores.analysis import ClassSummary  # noqa: E402

BAR = "#4C78A8"
BELOW = "#B0B7C3"
AVG = "#E45756"


def plot_student_averages(summary: ClassSummary, out_path: str | Path, title: str) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    names = [s.name for s in summary.students]
    values = [s.average for s in summary.students]
    colors = [BAR if v >= summary.overall_average else BELOW for v in values]

    fig, ax = plt.subplots(figsize=(max(6, 0.7 * len(names) + 2), 4.8), dpi=150)
    bars = ax.bar(names, values, color=colors, width=0.65)
    ax.bar_label(bars, labels=[f"{v:.1f}" for v in values], padding=3, fontsize=8)

    ax.axhline(summary.overall_average, color=AVG, linewidth=1.5, linestyle="--")
    ax.text(
        len(names) - 0.5, summary.overall_average + 1.2,
        f"Class average {summary.overall_average:.1f}",
        color=AVG, ha="right", va="bottom", fontsize=9, fontweight="bold",
    )

    ax.set_ylim(0, 105)
    ax.set_ylabel("Average score (0–100)")
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=22)
    ax.text(0, 1.02, "Blue = at or above the class average, grey = below",
            transform=ax.transAxes, fontsize=8.5, color="#555555")
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, alpha=0.3)
    ax.set_axisbelow(True)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return out_path
