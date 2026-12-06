"""Figures in the style of the first version's agreement charts (one bar per dimension,
sorted, red-to-green by value, Krippendorff thresholds 0.67 and 0.80 as dashed lines).

Needs matplotlib (the only non-standard dependency; see requirements.txt). Reads the CSV
files written by 02, 03 and 07; run them first (run_all.py does).

    python 08_figures.py

Outputs (outputs/figures/, PNG at 200 dpi and PDF):
- fig_model_vs_expert_<type>    DeepSeek V4.1 Flash vs expert, per contribution type
- fig_among_models              alpha among the three models (same cells), all types
- fig_post_edit_<type>          proposal vs final code after expert review, per type
- fig_v1_vs_release             first version vs release on the papers present in both
- fig_v6_vs_v7                  V6 inter-annotator alpha vs V7 model-expert alpha
"""

from __future__ import annotations

import csv
import math
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()
from matplotlib import colors  # noqa: E402

from common import OUT, PAPER_TYPES  # noqa: E402

FIG = OUT / "figures"
FIG.mkdir(exist_ok=True)
CMAP = figstyle.alpha_cmap()
NORM = colors.Normalize(vmin=0.0, vmax=1.0, clip=True)
MIN_CELLS = 10
PER_ROW = 20  # bars per row; longer charts are split into stacked rows
MAIN_MODEL = "DeepSeek V4.1 Flash"
TITLES = {"surveys": "Surveys", "datasets": "Datasets", "models": "Models", "benchmarks": "Benchmarks"}


def read(name: str) -> list[dict]:
    with (OUT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pretty(tag: str) -> str:
    return "\n".join(textwrap.wrap(tag.replace("_", " ").title(), 12))


def thresholds(ax) -> None:
    ax.axhline(0.667, ls="--", lw=1.2, color="#D9A900", label="Tentative (0.67)")
    ax.axhline(0.80, ls="--", lw=1.2, color="#9C3F00", label="Good (0.80)")


def bars(items: list[tuple[str, float, int]], title: str, name: str, ylabel="Krippendorff's α (MASI)") -> None:
    items = [(d, a, n) for d, a, n in items if not math.isnan(a) and n >= MIN_CELLS]
    if len(items) < 2:
        print(f"skip {name}: fewer than 2 dimensions with {MIN_CELLS}+ cells")
        return
    items.sort(key=lambda x: -x[1])
    rows = [items[i:i + PER_ROW] for i in range(0, len(items), PER_ROW)]
    width = max(8, 1.0 * min(len(items), PER_ROW))
    fig, axes = plt.subplots(len(rows), 1, figsize=(width, 4.4 * len(rows)), squeeze=False)
    lo = min(0.0, min(a for _, a, _ in items) - 0.1)
    for r, (ax, chunk) in enumerate(zip(axes[:, 0], rows)):
        xs = range(len(chunk))
        vals = [a for _, a, _ in chunk]
        ax.bar(xs, vals, width=0.6, color=[CMAP(NORM(v)) for v in vals])
        for x, v in zip(xs, vals):
            ax.text(x, v + (0.02 if v >= 0 else -0.02), f"{v:.2f}", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=8, color="#2B2723")
        thresholds(ax)
        ax.axhline(0, color="black", lw=0.8)
        ax.set_xticks(list(xs))
        ax.set_xticklabels([pretty(d) + f"\n(n={n})" for d, _, n in chunk], rotation=40, ha="right", fontsize=8)
        ax.set_xlim(-0.6, PER_ROW - 0.4 if len(rows) > 1 else len(chunk) - 0.4)
        ax.set_ylim(lo, 1.12)
        ax.set_ylabel(ylabel)
        ax.spines[["top", "right"]].set_visible(False)
        if r == 0:
            ax.set_title(title)
            ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200)
    plt.close(fig)
    print(f"wrote figures/{name}")


def f(x: str) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


def main() -> None:
    rows = read("model_vs_expert_by_dim_type.csv")
    for t in PAPER_TYPES:
        items = [(r["dimension"], f(r["alpha"]), int(r["cells"])) for r in rows
                 if r["model"] == MAIN_MODEL and r["paper_type"] == t]
        bars(items, f"{TITLES[t]} subset: {MAIN_MODEL} vs. expert (V7)", f"fig_model_vs_expert_{t}")

    rows = read("model_vs_expert_by_dim.csv")
    bars([(r["dimension"], f(r["alpha_among_models"]), int(r["n_common"])) for r in rows],
         "Agreement among the three annotation models (V7, same cells)", "fig_among_models")

    rows = read("proposals_by_dim_type.csv")
    for t in PAPER_TYPES:
        items = [(r["dimension"], f(r["alpha_post_edit"]), int(r["decisions"])) for r in rows if r["paper_type"] == t]
        bars(items, f"{TITLES[t]} subset: model proposal vs. final expert code", f"fig_post_edit_{t}")

    rows = read("v1_vs_release_by_dim.csv")
    bars([(r["dimension"], f(r["alpha_v1_vs_release"]), int(r["cells_in_both"])) for r in rows],
         "First version (V6 codes mapped to V7) vs. revised release", "fig_v1_vs_release")

    # V6 vs V7, paired bars
    rows = [r for r in read("v6_to_v7.csv") if r["v7_model_vs_expert_alpha"]]
    rows.sort(key=lambda r: f(r["v6_alpha_min"]))
    fig, ax = plt.subplots(figsize=(max(8, 0.9 * len(rows)), 4.6))
    xs = range(len(rows))
    v6 = [f(r["v6_alpha_min"]) for r in rows]
    v7 = [max(f(a) for a in r["v7_model_vs_expert_alpha"].split("; ")) for r in rows]
    ax.bar([x - 0.2 for x in xs], v6, width=0.4, color="#C9C3BA", label="V6: between annotators (min. over subsets)")
    ax.bar([x + 0.2 for x in xs], v7, width=0.4, color=[CMAP(NORM(v)) for v in v7],
           edgecolor="#5E5852", linewidth=0.4, label=f"V7: {MAIN_MODEL} vs. expert (best successor)")
    thresholds(ax)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([pretty(r["v6_dimension"]) for r in rows], rotation=40, ha="right", fontsize=8)
    ax.set_ylim(min(0.0, min(v6 + v7) - 0.1), 1.12)
    ax.set_ylabel("Krippendorff's α (MASI)")
    ax.set_title("From the V6 to the V7 grid")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_v6_vs_v7.{ext}", dpi=200)
    plt.close(fig)
    print("wrote figures/fig_v6_vs_v7")


if __name__ == "__main__":
    main()
