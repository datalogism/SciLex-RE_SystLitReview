"""Cost vs performance (R1 ANA6; Section 6.7, Table tab:compute_cost).

    <annotation_metrics venv>/python -I 15_cost_vs_score.py     # after snapshot/05_cost_estimates.py and 04

Compute: centre of FLOPs (1) of snapshot/outputs/cost_estimates.csv (GPU-hours x device throughput x utilisation);
for papers without hardware, the value used to sort Table tab:compute_cost (GPU-hours on an assumed V100, reported
energy). Cost is the cost the paper documents: pre-training cost for pre-training papers (LUKE, MapRE, CorefBERT,
Matching the Blanks), fine-tuning cost otherwise, inference cost for prompted LLMs.
Performance: checked scores of the same systems (benchmark_records.csv, supervision_verified.csv), as the gap to the
best checked score of the configuration. MATCH lists the pairs; only 12 systems have both.
Outputs: outputs/cost_vs_score.csv, outputs/fig_cost_vs_score.pdf/.png
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
COST = HERE.parent / "06_models" / "outputs" / "cost_estimates.csv"
V100, U = 125e12, 0.4
# cost label -> [(configuration, system name in benchmark_records / note)]
MATCH = {
    "LUKE": [("TACRED", "LUKE"), ("Re-TACRED", "LUKE (Yamada et al., 2020)")],
    "MapRE": [("FewRel-5w1s", "MapRE"), ("FewRel-5w5s", "MapRE"), ("FewRel-10w1s", "MapRE"), ("FewRel-10w5s", "MapRE")],
    "CorefBERT": [("DocRED", "CorefBERT base")],
    "Matching the Blanks": [("TACRED", "BERTEM+MTB (entity markers, entity start)"), ("SemEval2010T8", "BERTEM+MTB (entity markers, entity start)"),
                            ("FewRel-5w1s", "BERTEM+MTB"), ("FewRel-5w5s", "BERTEM+MTB")],
    "DeepStruct": [("TACRED", "DeepStruct"), ("CoNLL04", "DeepStruct"), ("ACE2005", "DeepStruct"), ("NYT24-exact", "DeepStruct")],
    "REBEL": [("CoNLL04", "REBELpre-training"), ("NYT24-exact", "REBELpre-training"), ("Re-TACRED", "REBEL")],
    "ASP": [("CoNLL04", "ASP + l")],
    "DREEAM": [("DocRED-DS", "DREEAM"), ("Re-DocRED", "DREEAM")],
    "DuRE": [("Re-DocRED", "DuRE")],
    "BERT-GT": [("CDR", "BERT-GT")],
    "SIRE": [("DocRED", "SIRE-BERT")],
    "QA4RE": [("TACRED", "QA4RE zero-shot")],
}
EXTRA = {("TACRED", "QA4RE zero-shot"): 52.2}  # data/supervision_verified.csv (zero-shot, full test set)
PHASE = {"FT": "fine-tuning", "PT": "pre-training", "PT+FT": "pre-training and fine-tuning", "Inference": "inference (prompted LLM)"}
COL = {"fine-tuning": "#E07B00", "pre-training": "#D9A900", "pre-training and fine-tuning": "#9C3F00", "inference (prompted LLM)": "#8C847B"}
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return None


def compute(c) -> tuple[float, bool]:
    if num(c.get("flops_min")):
        return math.sqrt(num(c["flops_min"]) * num(c["flops_max"])), False
    if num(c.get("gpu_h_min")):
        return math.sqrt(num(c["gpu_h_min"]) * num(c["gpu_h_max"])) * 3600 * V100 * U, True
    if c["label"] == "DeepStruct":  # < 4,000 kWh reported on 64 A100 (0.4 kW, PUE 1.5)
        return 4000 / (0.4 * 1.5) * 3600 * 312e12 * U, True
    return 0.0, True


def main() -> None:
    cost = {c["label"]: c for c in csv.DictReader(COST.open(encoding="utf-8"))}
    rec = [r for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8")) if "unverified" not in r["status"]]
    best = defaultdict(float)
    score = {}
    for r in rec:
        best[r["config"]] = max(best[r["config"]], float(r["score"]))
        score[(r["config"], r["model"])] = float(r["score"])
    score.update(EXTRA)
    pts = []
    for label, pairs in MATCH.items():
        c = cost.get(label)
        if c is None and label == "DeepStruct":  # no training time reported: placed on its reported energy (compute())
            c = {"label": "DeepStruct", "phase": "PT+FT", "gpu_h_min": "", "gpu_h_max": "", "device": "A100"}
        if c is None:  # no documented GPU-hours in the 2026-11-24 extraction (e.g. Matching the Blanks)
            print("no documented cost", label)
            continue
        flops, derived = compute(c)
        for cfg, system in pairs:
            s = score.get((cfg, system))
            if s is None:
                print("missing score", label, cfg, system)
                continue
            pts.append(dict(system=label, config=cfg, score=s, gap=round(s - best[cfg], 2), flops=flops, flops_derived=derived,
                            phase=PHASE[c["phase"]], gpu_hours=f"{c['gpu_h_min']}-{c['gpu_h_max']}", device=c["device"]))
    with (OUT / "cost_vs_score.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(pts[0]))
        w.writeheader()
        w.writerows(pts)

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 6.8, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    by = defaultdict(list)
    for p in pts:
        by[p["system"]].append(p)
    for sysname, ps in by.items():
        x = ps[0]["flops"]
        gaps = [p["gap"] for p in ps]
        col = COL[ps[0]["phase"]]
        ax.plot([x, x], [min(gaps), max(gaps)], color=col, lw=1, alpha=0.5, zorder=1)
        for p in ps:
            ax.scatter(x, p["gap"], s=22, color="white" if p["flops_derived"] else col, edgecolors=col, lw=1.1, zorder=3)
        ax.annotate(sysname, (x, max(gaps)), xytext=(4, 4), textcoords="offset points", fontsize=6, color=INK2)
    ax.set_xscale("log")
    ax.set_xlim(1e16, 1e22)
    ax.axhline(0, color=MUTED, lw=0.6, ls=":")
    ax.set_xlabel("Documented compute (FLOPs; pre-training cost for pre-training papers, fine-tuning or inference cost otherwise)")
    ax.set_ylabel("Gap to the best checked score\nof the configuration (points)")
    ax.grid(color=GRID, lw=0.4)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    h = [plt.Line2D([], [], ls="", marker="o", ms=5, color=c, label=k) for k, c in COL.items()]
    h.append(plt.Line2D([], [], ls="", marker="o", ms=5, mfc="white", mec=MUTED, label="hollow: compute derived (no hardware or GPU-hours)"))
    fig.legend(handles=h, loc="lower center", ncol=3, frameon=False, fontsize=6.2, bbox_to_anchor=(0.5, -0.12))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_cost_vs_score.{ext}", dpi=200, bbox_inches="tight")
    for s, ps in sorted(by.items(), key=lambda kv: kv[1][0]["flops"]):
        print(f"{s:20} {ps[0]['flops']:.1e}{'*' if ps[0]['flops_derived'] else ' '} {ps[0]['phase']:28} "
              + ", ".join(f"{p['config']} {p['score']:g} ({p['gap']:+.1f})" for p in ps))


if __name__ == "__main__":
    main()
