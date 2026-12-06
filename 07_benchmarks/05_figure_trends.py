"""Figure (draft): best score over time per evaluation configuration (small multiples).

    <annotation_metrics venv>/python -I 05_figure_trends.py     # after 04 and 02 --source records

One panel per configuration of Table 13: every checked or corroborated result (dot, by year), the
best score so far (step line), and the band within sampling error of the final best score
(2 sqrt(2) SE, alpha = 1) that defines the plateau year. Colour = status of the configuration.
Output: outputs/fig_trends_records.pdf / .png
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"
COL = {"discriminative": "#E07B00", "watch": "#E07B00", "saturated": "#D9A900", "stagnant": "#9C3F00"}
SKIP = {"NYT24-unspecified", "WebNLG-unspecified", "DocRED-IgnF1", "NYT10-Riedel-AUC"}
LABEL = {"NYT24-exact": "NYT, exact", "NYT24-partial": "NYT*, partial", "NYT29": "NYT10-HRL", "NYT11-HRL": "NYT11-HRL",
         "WebNLG-exact": "WebNLG, exact", "WebNLG-partial": "WebNLG*, partial", "TACRED": "TACRED",
         "SemEval2010T8": "SemEval-2010 T8", "DocRED": "DocRED", "DocRED-DS": "DocRED + distant", "Re-DocRED": "Re-DocRED",
         "FewRel-5w1s": "FewRel 5w1s", "FewRel-5w5s": "FewRel 5w5s", "FewRel-10w1s": "FewRel 10w1s",
         "FewRel-10w5s": "FewRel 10w5s", "ACE2005": "ACE05", "SciERC": "SciERC", "CoNLL04": "CoNLL04", "ADE": "ADE",
         "CDR": "CDR", "GDA": "GDA", "ChemProt": "ChemProt", "DDI": "DDI 2013"}


# rows = metric families (what the score measures), then configurations by decreasing S
FAMILIES = [
    ("Triple F1\n(joint extraction,\nsentence level)", ["NYT24-exact", "NYT24-partial", "NYT29", "NYT11-HRL", "WebNLG-exact", "WebNLG-partial"]),
    ("Relation F1\n(end-to-end,\nentities predicted)", ["ACE2005", "CoNLL04", "SciERC", "ADE"]),
    ("Relation F1\n(classification,\ngold entities)", ["SemEval2010T8", "TACRED", "ChemProt", "DDI"]),
    ("Fact F1\n(document level)", ["DocRED", "DocRED-DS", "Re-DocRED", "CDR", "GDA"]),
    ("Accuracy\n(N-way K-shot)", ["FewRel-5w1s", "FewRel-5w5s", "FewRel-10w1s", "FewRel-10w5s"]),
]


def main() -> None:
    res = {r["config"]: r for r in json.load((OUT / "saturation_records.json").open(encoding="utf-8"))
           if "S" in r and r["config"] not in SKIP}
    pts = {}
    for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8")):
        if r["config"] in res and "unverified" not in r["status"] and "dropped" not in r["status"]:
            pts.setdefault(r["config"], []).append((int(r["year"]), float(r["score"]) / 100))
    ncol = 6
    rows = [(name, sorted([c for c in cs if c in res], key=lambda c: -res[c]["S"])) for name, cs in FAMILIES]
    nrow = len(rows)
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 6, "axes.edgecolor": MUTED, "axes.linewidth": 0.5,
                         "xtick.color": INK2, "ytick.color": INK2})
    fig, axes = plt.subplots(nrow, ncol, figsize=(7.4, 1.3 * nrow + 0.4), sharex=True)
    cells = []
    for i, (name, cs) in enumerate(rows):
        axes[i][0].set_ylabel(name, fontsize=6.3, color=INK, rotation=0, ha="right", va="center", labelpad=4)
        for j in range(ncol):
            if j < len(cs):
                cells.append((axes[i][j], cs[j]))
            else:
                axes[i][j].axis("off")
    for ax, c in cells:
        r, col = res[c], COL[res[c]["status"]]
        ys = sorted(pts[c])
        tol = 2 * math.sqrt(2) * math.sqrt(r["s1"] * (1 - r["s1"]) / r["n"])
        ax.axhspan(r["s1"] - tol, min(r["s1"] + tol, 1), color=col, alpha=0.15, lw=0)
        ax.scatter([y for y, _ in ys], [s for _, s in ys], s=6, color="#C9C3BA", lw=0, zorder=2)
        years = list(range(min(y for y, _ in ys), 2026))
        best, line = 0, []
        for y in years:
            best = max([best] + [s for yy, s in ys if yy == y])
            line.append(best)
        ax.step(years, line, where="post", color=col, lw=1.2, zorder=3)
        ax.axvline(r["plateau_year"], color=col, lw=0.6, ls=":", zorder=1)
        lo = min(s for _, s in ys)
        ax.set_ylim(max(0, lo - 0.03), min(1.0, r["s1"] + max(tol, 0.02) + 0.01))
        ax.set_xlim(2014.5, 2025.5)
        ax.set_title(f"{LABEL[c]}\nS={r['S']:.2f}, {r['status']}", fontsize=5.6, color=INK, loc="left", pad=2,
                     linespacing=1.1)
        ax.grid(axis="y", color=GRID, lw=0.4)
        ax.tick_params(length=2, pad=1)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    for ax, c in cells:
        ax.set_xticks([2016, 2020, 2024])
        ax.tick_params(labelbottom=True, labelsize=5.3)
    handles = [plt.Line2D([], [], color=COL["stagnant"], lw=1.2, label="best score so far (stagnant)"),
               plt.Line2D([], [], color=COL["discriminative"], lw=1.2, label="best score so far (watch / discriminative)"),
               plt.Line2D([], [], ls="", marker="o", ms=3, color="#C9C3BA", label="system (year of first report)"),
               plt.Line2D([], [], color=MUTED, lw=0.6, ls=":", label="plateau year")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=6.3, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.03, 1, 1), h_pad=0.6, w_pad=0.4)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_trends_records.{ext}", dpi=200, bbox_inches="tight")
    print("written outputs/fig_trends_records.pdf/.png")


if __name__ == "__main__":
    main()
