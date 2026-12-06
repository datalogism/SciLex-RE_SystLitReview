"""Figures for the tag-based drivers (10_tag_drivers.py).

    <annotation_metrics venv>/python -I 11_figure_tags.py     # after 10_tag_drivers.py

fig_frontier: gap between a system's score and the state of the art of its configuration at publication
    (0 = set or matched it), one dot per proposed system, by architecture (BACKBONE_FAMILY), pre-trained
    model (PTM) and graph layers (ARCHI_COMPONENT); bar = median; right: share that set the state of the art.
fig_extraction_errors: share of the hand-checked extracted scores that needed a correction, by factor, split
    into corrected value / wrong configuration (moved or other dataset, metric, setting) / removed.
"""

from __future__ import annotations

import csv
import random
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"
ARCH_COL = {"encoder-only": "#E07B00", "encoder-decoder": "#D9A900", "decoder-only": "#9C3F00",
            "non-Transformer": "#8C847B", "not coded": "#C9C3BA"}
CLIP = -15


def frontier() -> None:
    rows = list(csv.DictReader((OUT / "tag_frontier.csv").open(encoding="utf-8")))
    for r in rows:
        r["gap"] = float(r["gap"])
    panels = [("Architecture", "backbone", ["encoder-only", "encoder-decoder", "decoder-only", "non-Transformer", "not coded"]),
              ("Pre-trained model", "ptm", ["domain BERT (Sci/Bio/PubMed)", "RoBERTa/DeBERTa", "BERT/SpanBERT/ALBERT", "T5/BART",
                                            "word vectors only (GloVe, word2vec)", "other", "not coded"]),
              ("Task layers", "graph_layers", ["no graph layers", "graph layers"])]
    heights = [len(p[2]) for p in panels]
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 6.8, "axes.edgecolor": MUTED, "axes.linewidth": 0.5,
                         "xtick.color": INK2, "ytick.color": INK2})
    fig, axes = plt.subplots(len(panels), 1, figsize=(6.6, 5.2), sharex=True, gridspec_kw={"height_ratios": heights, "hspace": 0.35})
    rnd = random.Random(3)
    for ax, (title, fac, order) in zip(axes, panels):
        order = [g for g in order if any(r[fac] == g for r in rows)]
        for i, g in enumerate(order):
            rs = [r for r in rows if r[fac] == g]
            for r in rs:
                ax.scatter(max(r["gap"], CLIP) + rnd.uniform(-0.15, 0.15), i + rnd.uniform(-0.22, 0.22), s=12,
                           color=ARCH_COL.get(r["backbone"], MUTED), edgecolors="white", lw=0.4, zorder=3,
                           marker="<" if r["gap"] < CLIP else "o")
            med = statistics.median(r["gap"] for r in rs)
            ax.plot([med, med], [i - 0.32, i + 0.32], color=INK, lw=1.4, zorder=4)
            sota = sum(r["sota"] == "True" for r in rs)
            ax.text(1.6, i, f"{sota}/{len(rs)}", va="center", ha="left", fontsize=6.3, color=INK)
        ax.set_yticks(range(len(order)))
        ax.set_yticklabels(order)
        ax.set_ylim(len(order) - 0.5, -0.5)
        ax.axvline(0, color=MUTED, lw=0.6, ls=":", zorder=1)
        ax.set_title(title, loc="left", fontsize=7.2, color=INK, pad=2)
        ax.grid(axis="x", color=GRID, lw=0.4)
        ax.tick_params(axis="y", length=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
    axes[0].text(1.6, -0.9, "set the\nstate of the art", fontsize=6, color=MUTED, ha="left", va="bottom")
    axes[-1].set_xlim(CLIP - 0.8, 3.2)
    axes[-1].set_xlabel("Gap to the state of the art of the configuration at publication (F1 points; bar: median; "
                        f"< {CLIP} clipped)")
    h = [plt.Line2D([], [], ls="", marker="o", ms=4, color=c, label=k) for k, c in ARCH_COL.items()]
    fig.legend(handles=h, loc="lower center", ncol=5, frameon=False, fontsize=6.2, bbox_to_anchor=(0.5, -0.05),
               title="dot colour: architecture of the system", title_fontsize=6.2)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_frontier.{ext}", dpi=200, bbox_inches="tight")


def errors() -> None:
    rows = list(csv.DictReader((OUT / "tag_reporting_errors.csv").open(encoding="utf-8")))

    def kind(v):
        if v == "ok":
            return None
        if v == "corrected":
            return "corrected value"
        if v in ("drop", "wrong-system", "not found"):
            return "removed"
        return "wrong configuration"

    groups = [("All checked scores", lambda r: True),
              ("Best scores of the configurations", lambda r: r["kind"] == "top scores"),
              ("LLM scores", lambda r: r["kind"] == "LLM scores"),
              (None, None),
              ("Paper's own model", lambda r: r["role"] == "own model"),
              ("Baseline copied in a table", lambda r: r["role"] == "baseline"),
              (None, None),
              ("Table read from LaTeX", lambda r: r["table_source"] == "latex"),
              ("Table read from PDF", lambda r: r["table_source"] == "pdf"),
              (None, None),
              ("Version stated (tag)", lambda r: r["version_stated"] == "stated"),
              ("Version unstated (tag)", lambda r: r["version_stated"] == "unstated"),
              ("Version not coded", lambda r: r["version_stated"] == "not coded")]
    cols = {"corrected value": "#E07B00", "wrong configuration": "#D9A900", "removed": "#9C3F00"}
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    y, ticks, labels = 0, [], []
    for name, test in groups:
        if name is None:
            y += 0.5
            continue
        rs = [r for r in rows if test(r)]
        left = 0
        for k, c in cols.items():
            share = sum(kind(r["verdict"]) == k for r in rs) / len(rs) * 100
            ax.barh(y, share, left=left, height=0.62, color=c, edgecolor="white", lw=1)
            left += share
        ax.text(left + 1, y, f"{left:.0f}%  (n={len(rs)})", va="center", fontsize=6.3, color=INK)
        ticks.append(y)
        labels.append(name)
        y += 1
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels, fontsize=6.6)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Extracted scores needing a correction after checking the paper (%)")
    ax.grid(axis="x", color=GRID, lw=0.4)
    ax.tick_params(axis="y", length=0)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    h = [plt.Rectangle((0, 0), 1, 1, color=c, label=k) for k, c in cols.items()]
    ax.legend(handles=h, loc="lower right", frameon=False, fontsize=6.3)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_extraction_errors.{ext}", dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    frontier()
    errors()
    print("written outputs/fig_frontier.* and outputs/fig_extraction_errors.*")
