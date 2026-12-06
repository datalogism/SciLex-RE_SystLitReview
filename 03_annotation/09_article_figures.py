"""The three annotation figures of the article (08_figures.py draws the detailed ones).

Needs matplotlib. Reads the CSV files written by 02, 03 and 07 (run run_all.py first).

- fig_extension          how the revision extended the first version, per contribution type
- fig_llm_validation     (a) agreement of each model with the expert, independent of any proposal
                         (b) expert decisions on the proposals, per contribution type
- fig_alpha_by_dimension DeepSeek V4.1 Flash vs. expert per V7 dimension (style of the V6 figures)

Outputs: outputs/figures/<name>.pdf and .png
"""

from __future__ import annotations

import csv
import math
import textwrap
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()
from matplotlib import colors  # noqa: E402

from common import OUT  # noqa: E402

FIG = OUT / "figures"
FIG.mkdir(exist_ok=True)
CMAP = figstyle.alpha_cmap()
NORM = colors.Normalize(vmin=0.0, vmax=1.0, clip=True)
TYPES = [("models", "Models"), ("datasets", "Datasets"), ("benchmarks", "Benchmarks"), ("surveys", "Surveys")]
plt.rcParams.update({"font.size": 12, "axes.titlesize": 12})


def read(name: str) -> list[dict]:
    with (OUT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(fig, name: str) -> None:
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote figures/{name}")


def thresholds(ax, horizontal: bool = False) -> None:
    line = ax.axvline if horizontal else ax.axhline
    line(0.667, ls="--", lw=1.1, color="#D9A900", label="Tentative (0.67)")
    line(0.80, ls="--", lw=1.1, color="#9C3F00", label="Good (0.80)")


def fig_extension() -> None:
    rows = read("paper_status_by_paper.csv")
    cats = [("kept, enriched and corrected", "First version: enriched and corrected", "#5E5852"),
            ("kept, enriched", "First version: enriched", "#8C847B"),
            ("kept, corrected", "First version: corrected", "#A8A096"),
            ("kept, unchanged", "First version: unchanged", "#D6D0C7"),
            ("new, expert codes", "New: annotated", "#E07B00"),
            ("new, enrichment tags only", "New: not yet annotated", "#F2C99A"),
            ("kept, no V7 code", "First version: codes missing in release", "#C9C3BA")]
    groups = list(TYPES)  # papers without a contribution type are not shown
    counts = {g: Counter() for g, _ in groups}
    for r in rows:
        types = [t for t, _ in TYPES if t in r["types"].split(" ")[0].split("/")]
        for t in types:
            counts[t][r["status"]] += 1
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ys = list(range(len(groups)))[::-1]
    left = [0] * len(groups)
    for key, label, color in cats:
        vals = [counts[g][key] for g, _ in groups]
        if not any(vals):
            continue
        ax.barh(ys, vals, left=left, color=color, label=label, edgecolor="white", linewidth=0.6)
        for y, l, v in zip(ys, left, vals):
            if v >= 8:
                ax.text(l + v / 2, y, str(v), ha="center", va="center", fontsize=10,
                        color="white" if color in ("#5E5852", "#E07B00") else "black")
        left = [l + v for l, v in zip(left, vals)]
    for y, total in zip(ys, left):
        ax.text(total + 2, y, str(total), va="center", fontsize=11, fontweight="bold")
    ax.set_yticks(ys)
    ax.set_yticklabels([lab for _, lab in groups])
    ax.set_xlabel("Papers in the corpus (a paper of several types is counted in each)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(left) * 1.12)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=2, fontsize=10, frameon=False)
    save(fig, "fig_extension")


def fig_llm_validation() -> None:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [1, 1], "wspace": 0.6})
    # (a) agreement with the expert, independent of any proposal
    rows = [r for r in read("model_vs_expert.csv") if r["paper_type"] == "all" and int(r["cells"]) >= 100]
    rows.sort(key=lambda r: float(r["alpha"]))
    ys = range(len(rows))
    al = [float(r["alpha"]) for r in rows]
    err = [[a - float(r["alpha_lo"]) for a, r in zip(al, rows)], [float(r["alpha_hi"]) - a for a, r in zip(al, rows)]]
    a1.barh(ys, al, xerr=err, color=[CMAP(NORM(v)) for v in al], height=0.55, capsize=3, ecolor="#5E5852")
    for y, a, hi in zip(ys, al, [float(r["alpha_hi"]) for r in rows]):
        a1.text(max(hi, 0) + 0.03, y, f"{a:.2f}", va="center", fontsize=11)
    a1.axvline(0, color="black", lw=0.8)
    thresholds(a1, horizontal=True)
    a1.set_yticks(list(ys))
    a1.set_yticklabels([r["model"].replace(" (BM25 passages)", "") + "\n" +
                        f"exact match {float(r['exact']):.2f}, n={int(r['cells']):,}"
                        for r in rows], fontsize=10)
    a1.set_xlim(-0.4, 1.0)
    a1.set_xlabel("Krippendorff's α (MASI) with the expert, 95% CI")
    a1.set_title("(a) Blind model annotation vs. expert codes")
    a1.spines[["top", "right"]].set_visible(False)
    a1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.27), ncol=2, fontsize=10, frameon=False)
    # (b) expert decisions on the proposals
    by = {r["paper_type"]: r for r in read("proposals_by_type.csv")}
    present = [(t, lab) for t, lab in TYPES if t in by][::-1]
    ys = range(len(present))
    left = [0.0] * len(present)
    for key, label, color in [("accept_rate", "Accepted", "#8C847B"), ("correct_rate", "Corrected", "#E07B00"),
                              ("reject_rate", "Rejected", "#9C3F00")]:
        vals = [100 * float(by[t][key]) for t, _ in present]
        a2.barh(ys, vals, left=left, color=color, label=label, height=0.55)
        for y, l, v in zip(ys, left, vals):
            if v >= 6:
                a2.text(l + v / 2, y, f"{v:.0f}%", ha="center", va="center", fontsize=10)
        left = [l + v for l, v in zip(left, vals)]
    a2.set_yticks(list(ys))
    a2.set_yticklabels([lab + "\n" + f"{int(by[t]['decisions']):,} proposals" for t, lab in present], fontsize=10)
    a2.set_xlim(0, 100)
    a2.set_xlabel("Share of model proposals (%)")
    a2.set_title("(b) Expert review of the model proposals")
    a2.spines[["top", "right"]].set_visible(False)
    a2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.27), ncol=3, fontsize=10, frameon=False)
    save(fig, "fig_llm_validation")


def fig_alpha_by_dimension(min_cells: int = 15, per_row: int = 12) -> None:
    col = "DeepSeek V4.1 Flash"
    items = []
    for r in read("model_vs_expert_by_dim.csv"):
        a, n = r.get(f"alpha_{col}", ""), int(r.get(f"n_{col}", 0) or 0)
        if a not in ("", None) and n >= min_cells and not math.isnan(float(a)):
            items.append((r["dimension"], float(a), n))
    items.sort(key=lambda x: -x[1])
    rows = [items[i:i + per_row] for i in range(0, len(items), per_row)]
    fig, axes = plt.subplots(len(rows), 1, figsize=(10, 3.4 * len(rows)), squeeze=False)
    lo = min(0.0, min(a for _, a, _ in items) - 0.12)
    for k, (ax, chunk) in enumerate(zip(axes[:, 0], rows)):
        xs = range(len(chunk))
        vals = [a for _, a, _ in chunk]
        ax.bar(xs, vals, width=0.6, color=[CMAP(NORM(v)) for v in vals])
        for x, v in zip(xs, vals):
            ax.text(x, v + (0.03 if v >= 0 else -0.03), f"{v:.2f}", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=8)
        thresholds(ax)
        ax.axhline(0, color="black", lw=0.8)
        ax.set_xticks(list(xs))
        ax.set_xticklabels(["\n".join(textwrap.wrap(d.replace("_", " ").title(), 11, break_long_words=False)) + f"\n(n={n})"
                            for d, _, n in chunk], fontsize=8)
        ax.set_xlim(-0.6, per_row - 0.4)
        ax.set_ylim(lo, 1.1)
        ax.set_ylabel("α (MASI)")
        ax.spines[["top", "right"]].set_visible(False)
        if k == 0:
            ax.legend(loc="upper right", fontsize=8, frameon=False)
    save(fig, "fig_alpha_by_dimension")


if __name__ == "__main__":
    fig_extension()
    fig_llm_validation()
    fig_alpha_by_dimension()
