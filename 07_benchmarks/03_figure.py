"""Figure: which RE benchmarks still discriminate between systems (Section 7.3).

    <annotation_metrics venv>/python -I 03_figure.py     # after 02_saturation.py; needs matplotlib

(a) Saturation map: x = saturation index S (k = 5, alpha = 0.5; whisker to S with k = 3),
    y = gap between the best score and a perfect score (1 - s_1). Right = best systems
    indistinguishable; bottom-right = saturated, top-right = stagnant, left = still discriminative.
(b) Scores per configuration: every reported score (dot), the k best highlighted, and the band
    s_1 +/- 2 SE(s_1) (alpha = 0.5): top systems inside the band cannot be told apart.

Outputs: outputs/fig_saturation.pdf / .png (copied to src/img/benchmark/).
"""

from __future__ import annotations

import csv
import json
import math
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
SRC_IMG = HERE.parent.parent / "src" / "img" / "benchmark"

INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"
# categorical slots 1-3 of the reference palette (validated all-pairs for scatter forms)
COL = {"discriminative": "#E07B00", "watch": "#E07B00", "saturated": "#D9A900", "stagnant": "#9C3F00"}
MARK = {"discriminative": "o", "watch": "o", "saturated": "s", "stagnant": "^"}
LABEL = {"NYT24-exact": "NYT exact", "NYT24-partial": "NYT* partial", "NYT29": "NYT10-HRL", "NYT11-HRL": "NYT11-HRL",
         "WebNLG-exact": "WebNLG exact", "WebNLG-partial": "WebNLG* partial", "TACRED": "TACRED", "TACREV": "TACREV",
         "SemEval2010T8": "SemEval-2010 T8", "DocRED": "DocRED", "DocRED-DS": "DocRED +distant", "Re-DocRED": "Re-DocRED",
         "FewRel-5w1s": "FewRel 5w1s", "FewRel-5w5s": "FewRel 5w5s", "FewRel-10w1s": "FewRel 10w1s",
         "FewRel-10w5s": "FewRel 10w5s", "ACE2005": "ACE05", "SciERC": "SciERC", "CoNLL04": "CoNLL04", "ADE": "ADE",
         "CDR": "CDR", "GDA": "GDA", "ChemProt": "ChemProt", "DDI": "DDI"}
SKIP = {"NYT24-unspecified", "WebNLG-unspecified", "DocRED-IgnF1", "NYT10-Riedel-AUC"}


def place_labels(ax, pts, fig):
    """Greedy label placement: first candidate offset whose box overlaps no placed label nor point."""
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    placed = []
    pix = [ax.transData.transform((x, y)) for x, y, _ in pts]
    cands = [(6, 0, "left"), (-6, 0, "right"), (5, 7, "left"), (-5, 7, "right"), (5, -7, "left"), (-5, -7, "right"),
             (0, 10, "center"), (0, -10, "center"), (8, 13, "left"), (-8, 13, "right"), (8, -13, "left"), (-8, -13, "right")]
    pref = {"NYT* partial": [(3, 9, "left")], "WebNLG exact": [(6, 3, "left")]}
    for (x, y, txt), (px, py) in zip(pts, pix):
        for dx, dy, ha in pref.get(txt, []) + cands:
            t = ax.annotate(txt, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=6, color=INK, ha=ha,
                            va="center", zorder=4)
            bb = t.get_window_extent(rend).expanded(1.05, 1.15)
            hit_pt = any(bb.contains(qx, qy) for qx, qy in pix)
            if not hit_pt and not any(bb.overlaps(o) for o in placed) and ax.bbox.contains(bb.x0, bb.y0)                     and ax.bbox.contains(bb.x1, bb.y1):
                placed.append(bb)
                break
            t.remove()
        else:
            t = ax.annotate(txt, (x, y), xytext=(6, 0), textcoords="offset points", fontsize=6, color=INK, va="center")
            placed.append(t.get_window_extent(rend))


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["clean", "records"], default="records")
    a_ = ap.parse_args()
    suffix = "" if a_.source == "clean" else "_records"
    res = [r for r in json.load((OUT / f"saturation{suffix}.json").open(encoding="utf-8"))
           if "S" in r and r["config"] not in SKIP]
    scores = {}
    data = "benchmark_clean.csv" if a_.source == "clean" else "benchmark_records.csv"
    for r in csv.DictReader((OUT / data).open(encoding="utf-8")):
        if "dropped" not in r["status"] and (a_.source == "clean" or "unverified" not in r["status"]):
            scores.setdefault(r["config"], []).append(float(r["score"]) / 100)

    # One row per configuration, shared by both panels and sorted by S (most saturated on top):
    # (a) S with its top-3 whisker on the status bands, and the gap to a perfect score written beside it;
    # (b) every reported score, the k best in the status colour, and the noise band s_1 +/- 2 SE(s_1).
    COLS = {"saturated": "#9C3F00", "stagnant": "#E07B00", "watch": "#D9A900", "discriminative": "#5E5852"}
    MK = {"saturated": "s", "stagnant": "^", "watch": "o", "discriminative": "o"}
    NAME = {"saturated": "saturated", "stagnant": "stagnant (top systems indistinguishable, far from 1)",
            "watch": "to watch", "discriminative": "still discriminative"}
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 7, "axes.edgecolor": MUTED,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.6})
    order = sorted(res, key=lambda r: -r["S"])
    nrow = len(order)
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 0.2 * nrow + 1.3), sharey=True,
                               gridspec_kw={"width_ratios": [1, 1.25], "wspace": 0.34})
    for x0, x1, txt, shade in ((0, 0.3, "still\ndiscriminative", "#F3F2EF"), (0.3, 0.7, "to watch", "#FAFAF8"),
                               (0.7, 1.0, "top systems\nindistinguishable", "#F6EEE4")):
        a.axvspan(x0, x1, color=shade, zorder=0, lw=0)
        a.text((x0 + x1) / 2, -0.75, txt, ha="center", va="center", color=MUTED, fontsize=6)
    for i, r in enumerate(order):
        st = r["status"]
        filled = st != "watch"
        a.plot([r["S"], r["S_k3"]], [i, i], color=COLS[st], lw=1.1, alpha=0.7, zorder=2, solid_capstyle="round")
        a.scatter([r["S"]], [i], s=30, marker=MK[st], zorder=3, linewidths=1.1, edgecolors=COLS[st] if not filled else "white",
                  facecolors=COLS[st] if filled else "white")
        # (b) scores
        se1 = math.sqrt(r["s1"] * (1 - r["s1"]) / r["n"] ** 0.5)
        lo, hi = r["s1"] - 2 * se1, min(r["s1"] + 2 * se1, 1)
        b.barh(i, hi - lo, left=lo, height=0.66, color=COLS[st], alpha=0.16, lw=0, zorder=1)
        sc = sorted(scores[r["config"]], reverse=True)
        b.scatter(sc[r["k"]:], [i] * len(sc[r["k"]:]), s=8, color="#C9C3BA", zorder=2, lw=0)
        b.scatter(sc[:r["k"]], [i] * r["k"], s=16, marker=MK[st], color=COLS[st] if filled else "white",
                  edgecolors=COLS[st] if not filled else "white", lw=0.8 if not filled else 0.5, zorder=3)
        b.text(1.015, i, f"{1 - r['s1']:.2f}", transform=b.get_yaxis_transform(), va="center", ha="left",
               fontsize=6.2, color=INK if st in ("stagnant", "saturated") else INK2)
    b.text(1.015, -0.75, "gap to 1", transform=b.get_yaxis_transform(), va="center", ha="left", fontsize=6, color=MUTED)
    a.axvline(0.3, color=GRID, lw=0.8, zorder=1)
    a.axvline(0.7, color=GRID, lw=0.8, zorder=1)
    a.set_yticks(range(nrow))
    a.set_yticklabels([LABEL[r["config"]] for r in order], fontsize=6.5)
    a.set_ylim(nrow - 0.5, -1.55)
    a.set_xlim(-0.03, 1.03)
    a.set_xlabel("Saturation index $S$ (top five; whisker: top three)")
    a.set_title("(a) Can the best systems still be told apart?", loc="left", fontsize=7.6, color=INK, pad=4)
    a.tick_params(axis="y", length=0)
    b.set_xlim(0.35, 1.0)
    b.set_xlabel("Reported F1 (band: best score $\pm$ 2 SE)")
    b.set_title("(b) Reported scores: the best ones in colour", loc="left", fontsize=7.6, color=INK, pad=4)
    b.grid(axis="x", color=GRID, lw=0.5, zorder=0)
    b.tick_params(axis="y", length=0)
    for ax in (a, b):
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
    present = [s for s in ("saturated", "stagnant", "watch", "discriminative") if any(r["status"] == s for r in res)]
    handles = [plt.Line2D([], [], ls="", marker=MK[s], ms=6, mec=COLS[s] if s == "watch" else "white",
                          mfc="white" if s == "watch" else COLS[s], label=NAME[s]) for s in present]
    handles.append(plt.Line2D([], [], ls="", marker="o", ms=4, mfc="#C9C3BA", mec="#C9C3BA", label="other reported scores"))
    fig.legend(handles=handles, loc="lower center", ncol=len(handles), bbox_to_anchor=(0.5, -0.045), frameon=False,
               fontsize=6.5, handletextpad=0.3, columnspacing=1.4)

    OUT.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_saturation{suffix}.{ext}", bbox_inches="tight", dpi=200)
    SRC_IMG.mkdir(parents=True, exist_ok=True)
    shutil.copy(OUT / f"fig_saturation{suffix}.pdf", SRC_IMG / "fig_saturation.pdf")
    print(f"written outputs/fig_saturation{suffix}.pdf/.png and src/img/benchmark/fig_saturation.pdf")


if __name__ == "__main__":
    main()
