"""Figures of Section 5 (dataset papers), from outputs/dataset_stats.json and outputs/dataset_papers.csv.

    python 01_dataset_analysis.py && python 02_dataset_figures.py      (needs matplotlib)

Writes outputs/figures/fig_dataset_tasks, fig_dataset_scale, fig_dataset_adoption (.pdf/.png).
Colours follow the other figures of the article: green = first version, blue = added by the revision.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
FIG = OUT / "figures"
FIG.mkdir(exist_ok=True)
COL = {"first version": "#5E5852", "added": "#E07B00"}
LAB = {"first version": "Selected in the first version", "added": "Added by the revision"}
INK, MUTED, GRID = "#2B2723", "#8C847B", "#E8E3DC"
plt.rcParams.update({"font.size": 10, "axes.titlesize": 10.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK})

stats = json.loads((OUT / "dataset_stats.json").read_text(encoding="utf-8"))
papers = list(csv.DictReader((OUT / "dataset_papers.csv").open(encoding="utf-8")))


def tidy(ax, grid_axis="x"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


# ---------- tasks ----------
TASKS = [("NER", "Named entity recognition"), ("CR", "Coreference resolution"), ("ET", "Entity typing"),
         ("EL", "Entity linking"), ("RI", "Relation identification"), ("RC", "Relation classification"),
         ("RE", "End-to-end relation extraction"), ("EventExtraction", "Event extraction"),
         ("SlotFilling", "Slot filling"), ("G2T", "Graph-to-text"), ("QA", "Question answering"),
         ("EvidenceExtraction", "Evidence extraction"), ("NaryRE", "N-ary relation extraction")]
by_origin = {o: Counter() for o in COL}
raw = Counter()
for p in papers:
    for t in filter(None, p["TASK"].split("|")):
        by_origin[p["origin"]][t] += 1
    for t in filter(None, p["TASK_raw"].split("|")):
        raw[t] += 1
coded = sum(1 for p in papers if p["TASK"])
# bars from top to bottom by number of papers (ties keep the pipeline order above)
TASKS = sorted(TASKS, key=lambda tl: -sum(by_origin[o][tl[0]] for o in COL))
fig, ax = plt.subplots(figsize=(7.2, 4.4))
ys = range(len(TASKS))
left = [0] * len(TASKS)
for o in COL:
    vals = [by_origin[o][t] for t, _ in TASKS]
    ax.barh(ys, vals, left=left, color=COL[o], label=LAB[o], height=0.62, edgecolor="white", linewidth=1)
    left = [a + b for a, b in zip(left, vals)]
for i, (t, _) in enumerate(TASKS):
    ax.text(left[i] + 0.6, i, f"{left[i]}", va="center", fontsize=8.5, color=INK)
ax.set_yticks(list(ys))
ax.set_yticklabels([l for _, l in TASKS])
ax.invert_yaxis()
ax.set_xlim(0, max(left) * 1.12)
ax.set_xlabel(f"Dataset papers (of the {coded} whose tasks are coded; several tasks per paper)")
tidy(ax)
ax.legend(frameon=False, loc="lower right", fontsize=8.5)
save(fig, "fig_dataset_tasks")

# ---------- scale vs knowledge bases ----------
DIMS = [("NB_DOC", "Documents"), ("NB_SENT", "Sentences / instances"), ("NB_TRIPLES", "Triples"),
        ("NB_REL_TYPE", "Relation types"), ("NB_ENTITY", "Entities"), ("NB_ENTITY_TYPE", "Entity types")]
# Orders of magnitude of the knowledge bases (Farber et al. 2018), as in the first version
KB = {"NB_TRIPLES": {"Wikidata": 9, "DBpedia": 9, "YAGO": 8, "Freebase": 9},
      "NB_REL_TYPE": {"Wikidata": 4, "DBpedia": 3, "YAGO": 2, "Freebase": 3},
      "NB_ENTITY": {"Wikidata": 8, "DBpedia": 6, "YAGO": 7, "Freebase": 8},
      "NB_ENTITY_TYPE": {"Wikidata": 5, "DBpedia": 2, "YAGO": 2, "Freebase": 4}}
fig, axes = plt.subplots(2, 3, figsize=(10, 5.6), sharex=True)
for ax, (d, title) in zip(axes.flat, DIMS):
    bottom = [0] * 10
    for o in COL:
        c = Counter(int(p[d].split("|")[0]) for p in papers if p[d] and p["origin"] == o)
        vals = [c[b] for b in range(10)]
        ax.bar(range(10), vals, bottom=bottom, color=COL[o], width=0.7, edgecolor="white", linewidth=1)
        bottom = [a + b for a, b in zip(bottom, vals)]
    n = sum(bottom)
    top = max(bottom)
    for kb, b in KB.get(d, {}).items():
        same = [k for k, v in KB[d].items() if v == b]
        if kb != same[0]:
            continue
        ax.axvline(b, color=MUTED, linestyle=(0, (3, 2)), linewidth=1)
        abbr = {"Wikidata": "WD", "DBpedia": "DBP", "YAGO": "YAGO", "Freebase": "FB"}
        ax.text(b + 0.12, top * 1.5, "/".join(abbr[x] for x in same), ha="left", va="top", rotation=90,
                fontsize=7.5, color=MUTED)
    ax.set_title(f"{title} (n = {n})")
    ax.set_ylim(0, top * 1.55 if d in KB else top * 1.15)
    ax.set_xticks(range(10))
    ax.set_xticklabels([f"$10^{b}$" for b in range(10)], fontsize=8)
    tidy(ax, "y")
for ax in axes[:, 0]:
    ax.set_ylabel("Datasets")
handles = [plt.Rectangle((0, 0), 1, 1, color=COL[o]) for o in COL]
fig.legend(handles, [LAB[o] for o in COL], loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.03))
fig.text(0.5, -0.01, "Order of magnitude (bin $10^k$ = $[10^k, 10^{k+1})$); dashed lines: size of the knowledge bases",
         ha="center", fontsize=9, color=MUTED)
fig.tight_layout()
save(fig, "fig_dataset_scale")

# ---------- adoption ----------
adopt = sorted(papers, key=lambda p: -int(p["adoption"]))[:15]
pairs = stats["version_pairs_after_correction"]
fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.6), gridspec_kw={"width_ratios": [1.35, 1]})
ys = range(len(adopt))
a.barh(ys, [int(p["adoption"]) for p in adopt], color=[COL[p["origin"]] for p in adopt], height=0.62)
for i, p in enumerate(adopt):
    a.text(int(p["adoption"]) + 0.4, i, p["adoption"], va="center", fontsize=8.5)
a.set_yticks(list(ys))
a.set_yticklabels([f"{p['label']} ({p['year']})" for p in adopt], fontsize=8.5)
a.invert_yaxis()
a.set_xlabel(f"Model and benchmark papers evaluating on it (of {stats['adoption']['eval_papers']})")
a.set_title("(a) The 15 most used dataset papers")
tidy(a)
SEG = [("original_only", "Original only", "#A8A096"), ("both", "Both", "#5E5852"), ("corrected_only", "Corrected only", "#E07B00")]
ys = range(len(pairs))
left = [0] * len(pairs)
for key, lab, col in SEG:
    vals = [p[key] for p in pairs]
    b.barh(ys, vals, left=left, color=col, label=lab, height=0.55, edgecolor="white", linewidth=1)
    for i, v in enumerate(vals):
        if v:
            b.text(left[i] + v / 2, i, str(v), ha="center", va="center", fontsize=8.5, color="white")
    left = [x + v for x, v in zip(left, vals)]
b.set_yticks(list(ys))
b.set_yticklabels([f"{p['original']} vs {p['corrected']}\n(papers after {p['correction_year']})" for p in pairs], fontsize=8.5)
b.invert_yaxis()
b.set_xlabel("Model and benchmark papers")
b.set_title("(b) Original vs corrected versions")
b.legend(frameon=False, fontsize=8, loc="lower right")
tidy(b)
fig.tight_layout()
save(fig, "fig_dataset_adoption")
