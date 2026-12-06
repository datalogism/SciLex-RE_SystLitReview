"""Figure of Section 7.1: evaluation metrics and match criteria used by the model and benchmark papers.

    python 07_metric_figures.py      (needs matplotlib)  -> outputs/figures/fig_eval_metrics.pdf/.png

(a) Metrics (V7 code EVAL_METRIC), papers up to 2023 vs 2024-2026.
(b) Match criterion (V7 code MATCH_CRITERION) of the end-to-end RE papers, including those that do
    not state it.
(c) Match criteria per evaluation benchmark (benchmarks with at least 3 papers stating a criterion).
Palette: the project's warm bar-chart palette (orange = main series, mustard = 2nd series,
dark warm grey = reference, light warm grey = 'not stated' / context).
"""

from __future__ import annotations

import importlib.util
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

from codes import get, load_papers  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
ORANGE, GREY_D, MUSTARD, BROWN, GREY_L, OCHRE = "#E07B00", "#5E5852", "#D9A900", "#9C3F00", "#A8A096", "#7D6200"
INK = "#2B2723"
plt.rcParams.update({"font.size": 10, "axes.titlesize": 10.5, "axes.edgecolor": "#8C847B",
                     "xtick.color": "#5E5852", "ytick.color": "#5E5852", "text.color": INK})
spec = importlib.util.spec_from_file_location("m", HERE / "02_model_analysis.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

METRIC_LABEL = {"MicroF1": "Micro-F1", "Precision": "Precision", "Recall": "Recall", "Accuracy": "Accuracy",
                "MacroF1": "Macro-F1", "IgnF1": "Ign-F1 (DocRED)", "PAtN": "Precision@N", "AUCPR": "AUC-PR",
                "HumanEval": "Human evaluation", "HitsAtK": "Hits@k", "MRR": "MRR", "BLEU": "BLEU", "ROUGE": "ROUGE"}
CRIT = [("Strict", "Strict", ORANGE), ("Boundaries", "Boundaries", MUSTARD), ("SetOfStrings", "Set of strings", BROWN),
        ("KBID", "KB identifiers", OCHRE), ("HeadOnly", "Head only", GREY_D)]


def tidy(ax, axis="x"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis=axis, color="#E8E3DC", linewidth=0.7)
    ax.set_axisbelow(True)


def main() -> None:
    P = [p for p in load_papers() if {"models", "benchmarks"} & set(p["types"])]
    coded = [p for p in P if get(p, "EVAL_METRIC")]
    early = Counter(v for p in coded if (p["year"] or 0) <= 2023 for v in get(p, "EVAL_METRIC"))
    late = Counter(v for p in coded if (p["year"] or 0) >= 2024 for v in get(p, "EVAL_METRIC"))
    metrics = sorted(METRIC_LABEL, key=lambda k: -(early[k] + late[k]))
    metrics = [k for k in metrics if early[k] + late[k] > 0]

    fig = plt.figure(figsize=(12.5, 8.6))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], height_ratios=[1, 1], hspace=0.42, wspace=0.42)

    # (a) metrics
    a = fig.add_subplot(gs[:, 0])
    y = range(len(metrics))
    e = [early[k] for k in metrics]
    l_ = [late[k] for k in metrics]
    a.barh(y, e, color=ORANGE, height=0.62, label="2019–2023", edgecolor="white", linewidth=1)
    a.barh(y, l_, left=e, color=MUSTARD, height=0.62, label="2024–2026", edgecolor="white", linewidth=1)
    for i, (x1, x2) in enumerate(zip(e, l_)):
        a.text(x1 + x2 + 1, i, str(x1 + x2), va="center", fontsize=9)
    a.set_yticks(list(y))
    a.set_yticklabels([METRIC_LABEL[k] for k in metrics])
    a.invert_yaxis()
    a.set_xlabel(f"Papers (of the {len(coded)} model and benchmark papers whose metrics are coded)")
    a.set_title("(a) Evaluation metrics")
    a.legend(frameon=False, loc="lower right")
    tidy(a)

    # (b) match criterion of end-to-end RE papers
    b = fig.add_subplot(gs[0, 1])
    RE = [p for p in P if "RE" in get(p, "TASK")]
    cnt = Counter(v for p in RE for v in get(p, "MATCH_CRITERION"))
    stated = sum(1 for p in RE if get(p, "MATCH_CRITERION"))
    items = [(lab, cnt.get(k, 0), col) for k, lab, col in CRIT] + [("Not stated", len(RE) - stated, GREY_L)]
    items = [it for it in items if it[1] > 0]
    b.barh(range(len(items)), [v for _, v, _ in items], color=[c for _, _, c in items], height=0.62)
    for i, (_, v, _) in enumerate(items):
        b.text(v + 1, i, str(v), va="center", fontsize=9)
    b.set_yticks(range(len(items)))
    b.set_yticklabels([lab for lab, _, _ in items])
    b.invert_yaxis()
    b.set_xlabel(f"End-to-end RE papers (n = {len(RE)})")
    b.set_title("(b) Match criterion of end-to-end RE papers")
    tidy(b)

    # (c) match criteria per benchmark
    c = fig.add_subplot(gs[1, 1])
    per = defaultdict(Counter)
    for p in P:
        crits = get(p, "MATCH_CRITERION")
        if not crits:
            continue
        for d in {m.ds(x) for x in get(p, "DATASET_EVAL")}:
            for v in crits:
                per[d][v] += 1
    benches = sorted([d for d, v in per.items() if sum(v.values()) >= 3], key=lambda d: -sum(per[d].values()))[:8]
    left = [0] * len(benches)
    for k, lab, col in CRIT:
        vals = [per[d].get(k, 0) for d in benches]
        if sum(vals):
            c.barh(range(len(benches)), vals, left=left, color=col, label=lab, height=0.62, edgecolor="white", linewidth=1)
            left = [x + v for x, v in zip(left, vals)]
    c.set_yticks(range(len(benches)))
    c.set_yticklabels(benches)
    c.invert_yaxis()
    c.set_xlabel("Papers stating their match criterion")
    c.set_title("(c) Match criteria per benchmark")
    c.legend(frameon=False, fontsize=8.5, loc="lower right")
    tidy(c)

    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"fig_eval_metrics.{ext}", dpi=200, bbox_inches="tight")
    print("wrote fig_eval_metrics", {d: dict(per[d]) for d in benches})


if __name__ == "__main__":
    main()
