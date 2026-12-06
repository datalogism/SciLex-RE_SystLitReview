"""Model size vs performance (Section 7.4).

    <annotation_metrics venv>/python -I 14_size_vs_score.py     # after 04 and 02 --source records

data/system_sizes.csv: backbone, architecture and number of parameters of 92 systems (the 7 best of every
configuration of Table 13 and the proposed systems of fig_frontier), read in each system's own paper; the size
is the one stated by the paper or, otherwise, the standard size of its backbone; models without pre-trained
weights are set to 30M (< 50M). Decoder LLMs fine-tuned under the standard protocol (data/llm_verified.csv,
comparable = yes, size known) are added.
y = gap between the system's score and the best checked score of its configuration (points); one panel per
metric family; Spearman rho between log size and gap per family.
Outputs: outputs/size_vs_score.csv, outputs/fig_size_vs_score.pdf/.png
"""

from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT, DATA = HERE / "outputs", HERE / "data"
FAMILIES = [("Triple F1", ["NYT24-exact", "NYT24-partial", "NYT29", "NYT11-HRL", "WebNLG-exact", "WebNLG-partial"]),
            ("End-to-end F1", ["ACE2005", "CoNLL04", "SciERC", "ADE"]),
            ("Classification F1", ["SemEval2010T8", "TACRED", "ChemProt", "DDI"]),
            ("Document F1", ["DocRED", "DocRED-DS", "Re-DocRED", "CDR", "GDA"]),
            ("Few-shot accuracy", ["FewRel-5w1s", "FewRel-5w5s", "FewRel-10w1s", "FewRel-10w5s"])]
FAM = {c: f for f, cs in FAMILIES for c in cs}
COL = {"encoder-only": "#E07B00", "encoder-decoder / GLM": "#D9A900", "decoder-only (LLM)": "#9C3F00",
       "no pre-trained model": "#8C847B"}
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"


def arch(a: str) -> str:
    a = a.lower()
    if "llm" in a or (a.startswith("decoder-only") and "glm" not in a):
        return "decoder-only (LLM)"
    if "glm" in a or a.startswith("encoder-decoder"):
        return "encoder-decoder / GLM"
    if "non-transformer" in a or "from scratch" in a:
        return "no pre-trained model"
    return "encoder-only"


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def main() -> None:
    size = {r["key"]: r for r in csv.DictReader((DATA / "system_sizes.csv").open(encoding="utf-8")) if r["params_n"]}
    rec = [r for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8"))
           if r["config"] in FAM and "unverified" not in r["status"]]
    best = defaultdict(float)
    for r in rec:
        best[r["config"]] = max(best[r["config"]], float(r["score"]))
    pts = []
    for r in rec:
        s = size.get(r["key"])
        if not s:
            continue
        pts.append(dict(config=r["config"], family=FAM[r["config"]], system=r["model"], params=float(s["params_n"]),
                        architecture=arch(s["architecture"]), backbone=s["backbone"], score=float(r["score"]),
                        gap=round(float(r["score"]) - best[r["config"]], 2), source=s["params_source"]))
    sizes_llm = {"LLaMA-3-8B-Instruct": 8e9, "LLaMA-2-13B-Chat": 13e9, "Baichuan2-13B": 13e9, "GLM": 10e9}
    for r in csv.DictReader((DATA / "llm_verified.csv").open(encoding="utf-8")):
        if r["comparable"] == "yes" and r["setting_class"] == "fine-tuned" and r["config"] in FAM and r["llm"] in sizes_llm \
                and r["architecture"] == "decoder-only":
            pts.append(dict(config=r["config"], family=FAM[r["config"]], system=r["system"], params=sizes_llm[r["llm"]],
                            architecture="decoder-only (LLM)", backbone=r["llm"], score=float(r["score"]),
                            gap=round(float(r["score"]) - max(best[r["config"]], float(r["score"])), 2), source="stated"))
    with (OUT / "size_vs_score.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(pts[0]))
        w.writeheader()
        w.writerows(pts)

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 6.6, "axes.edgecolor": MUTED, "axes.linewidth": 0.5,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    fig, axes = plt.subplots(1, len(FAMILIES), figsize=(7.4, 2.6), sharey=True)
    lines = []
    for ax, (fam, _) in zip(axes, FAMILIES):
        ps = [p for p in pts if p["family"] == fam]
        for p in ps:
            ax.scatter(p["params"], max(p["gap"], -40), s=14, color=COL[p["architecture"]], edgecolors="white", lw=0.4, zorder=3,
                       marker="v" if p["gap"] < -40 else "o")
        rho = spearman([math.log(p["params"]) for p in ps], [p["gap"] for p in ps])
        pre = [p for p in ps if p["architecture"] != "no pre-trained model"]
        rho_pre = spearman([math.log(p["params"]) for p in pre], [p["gap"] for p in pre]) if len(pre) > 3 else float("nan")
        lines.append(f"{fam:20} n={len(ps):3}  rho(log size, gap) = {rho:+.2f}   pre-trained only: n={len(pre)}, rho = {rho_pre:+.2f}")
        ax.set_xscale("log")
        ax.set_xlim(1e7, 3e10)
        ax.set_ylim(-42, 2)
        ax.axhline(0, color=MUTED, lw=0.6, ls=":")
        ax.set_title(f"{fam}\n(n={len(ps)}, " + r"$\rho$" + f"={rho_pre:+.2f} pre-trained)", loc="left", fontsize=6.4, color=INK)
        ax.grid(color=GRID, lw=0.4)
        ax.set_xticks([1e8, 1e9, 1e10])
        ax.set_xticklabels(["100M", "1B", "10B"])
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("Gap to the best score of the configuration (points)")
    fig.text(0.5, -0.04, "Number of parameters (log scale; models without pre-trained weights set to 30M)", ha="center", fontsize=6.4, color=INK2)
    h = [plt.Line2D([], [], ls="", marker="o", ms=4, color=c, label=k) for k, c in COL.items()]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, fontsize=6.2, bbox_to_anchor=(0.5, -0.17))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_size_vs_score.{ext}", dpi=200, bbox_inches="tight")
    print(f"{len(pts)} system results with a size")
    print("\n".join(lines))
    big = sorted(pts, key=lambda p: -p["params"])[:8]
    for p in big:
        print(f"  {p['system'][:24]:24} {p['config']:14} {p['params'] / 1e9:5.1f}B  gap {p['gap']:+.1f}")


if __name__ == "__main__":
    main()
