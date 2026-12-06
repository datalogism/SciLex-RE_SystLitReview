"""Score vs amount of supervision, from checked values (Section 7.4).

    <annotation_metrics venv>/python -I 09_supervision_curves.py

data/supervision_verified.csv: best checked result per benchmark and supervision level, from zero-shot (no
weight update) to K labelled examples per relation, x % of the training set and full supervision. The 28
extracted candidates were checked against the papers (data/supervision_checks.csv): 13 correct, 2 corrected,
13 discarded. Discarded on purpose: Distill-RE and ODDA K-shot scores on TACRED/TACREV/Re-TACRED, whose
"micro-F1" counts no_relation (accuracy-like, about 40 points above the standard metric on TACRED); GPT-RE
(10-15 demonstrations chosen by a fully supervised model); "K=1" rows that are a tree-pruning parameter.
Hollow markers: protocol differs (test sample, no training on the benchmark).
Output: outputs/fig_supervision.pdf/.png
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT, DATA = HERE / "outputs", HERE / "data"
# x = share of the training set used (log scale). K examples per relation -> K x number of classes / training size
# (SemEval-2010 Task 8: 19 classes incl. Other, 8,000 training instances; TACRED: 42 classes, 68,124).
TRAIN = {"TACRED": (68124, 42), "TACREV": (68124, 42), "SemEval2010T8": (8000, 19), "DocRED": (3053, 97), "ADE": (4272, 1)}
ZERO_X = 0.03  # where zero-shot is drawn


def xpos(config: str, level: str) -> float:
    if level == "zero-shot":
        return ZERO_X
    if level == "full":
        return 100.0
    if level.endswith("%"):
        return float(level[:-1])
    n, classes = TRAIN[config]
    return 100.0 * int(level) * classes / n
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"
COL = {"fine-tuning": "#E07B00", "no weight update": "#D9A900"}
CONFIGS = ["TACRED", "TACREV", "SemEval2010T8", "DocRED", "ADE"]


def main() -> None:
    rows = list(csv.DictReader((DATA / "supervision_verified.csv").open(encoding="utf-8")))
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 6.5, "axes.edgecolor": MUTED, "axes.linewidth": 0.5,
                         "xtick.color": INK2, "ytick.color": INK2})
    fig, axes = plt.subplots(1, len(CONFIGS), figsize=(7.4, 2.5), sharey=True)
    for ax, c in zip(axes, CONFIGS):
        # % of the training set and full supervision form one curve; K examples per relation (prompt tuning,
        # other papers) form a second, dashed one: joining both would zigzag between methods
        ft = sorted((xpos(c, r["level"]), float(r["score"]), r) for r in rows if r["config"] == c and r["mode"] == "fine-tuning"
                    and not r["level"].isdigit())
        ax.plot([p[0] for p in ft], [p[1] for p in ft], color=COL["fine-tuning"], lw=1, alpha=0.7)
        kk = sorted((xpos(c, r["level"]), float(r["score"])) for r in rows if r["config"] == c and r["mode"] == "fine-tuning"
                    and r["level"].isdigit())
        ax.plot([p[0] for p in kk], [p[1] for p in kk], color=COL["fine-tuning"], lw=0.8, ls="--", alpha=0.7)
        for mode, mk in (("fine-tuning", "o"), ("no weight update", "^")):
            for r in rows:
                if r["config"] != c or r["mode"] != mode:
                    continue
                comp = r["comparable"] == "yes"
                ax.scatter(xpos(c, r["level"]), float(r["score"]), marker="D" if r["level"].isdigit() else mk,
                           s=18 if r["level"].isdigit() else 26, zorder=3, edgecolors=COL[mode], lw=1,
                           color=COL[mode] if comp else "white")
                if r["level"] in ("zero-shot", "full"):
                    ax.annotate(f"{r['system']}\n{r['size']}", (xpos(c, r["level"]), float(r["score"])), xytext=(3, -9 if r["level"] == "full" else 4),
                                textcoords="offset points", fontsize=4.8, color=INK2, ha="left" if r["level"] == "zero-shot" else "right")
        ax.set_title(c.replace("SemEval2010T8", "SemEval-2010 T8"), loc="left", fontsize=7, color=INK)
        ax.set_ylim(0, 100)
        ax.set_xscale("log")
        ax.set_xlim(0.015, 200)
        ax.set_xticks([ZERO_X, 1, 10, 100])
        ax.set_xticklabels(["zero-\nshot", "1 %", "10 %", "100 %"], fontsize=5.8)
        for r in rows:
            if r["config"] == c and r["level"] in ("8", "16", "32"):
                ax.annotate(f"K={r['level']}", (xpos(c, r["level"]), float(r["score"])), xytext=(0, -8), textcoords="offset points",
                            fontsize=4.8, color=INK2, ha="center")
        ax.grid(axis="y", color=GRID, lw=0.4)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("Best checked F1")
    fig.text(0.5, -0.02, "Share of the training set used (log scale; K = labelled examples per relation)", ha="center", fontsize=6.2, color=INK2)
    h = [plt.Line2D([], [], color=COL["fine-tuning"], marker="o", ms=4, label="fine-tuned on x % of the training set"),
         plt.Line2D([], [], color=COL["fine-tuning"], marker="D", ms=3.5, ls="--", label="fine-tuned on K examples per relation"),
         plt.Line2D([], [], ls="", color=COL["no weight update"], marker="^", ms=4, label="no training on the benchmark (prompting or zero-shot transfer)"),
         plt.Line2D([], [], ls="", marker="o", ms=4, mfc="white", mec=MUTED, label="hollow: different protocol (test sample, transfer)")]
    fig.legend(handles=h, loc="lower center", ncol=2, frameon=False, fontsize=6, bbox_to_anchor=(0.5, -0.2))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_supervision.{ext}", dpi=200, bbox_inches="tight")
    print("written outputs/fig_supervision.*")


if __name__ == "__main__":
    main()
