"""Figures of Sections 6.1-6.5 (model papers), from outputs/model_stats.json. Needs matplotlib.

    python 02_model_analysis.py && python 03_model_figures.py

fig_models_datasets: (a) evaluation vs training use of the most used datasets, (b) relation types of the
  evaluation datasets (largest schema a model is evaluated on).
fig_models_tasks_inputs: (a) tasks (subsumption applied), (b) inputs.
fig_models_architectures: (a) backbone family by year, (b) task-specific components by period
  (text / graph / representation), (c) most used pre-trained models.
fig_models_training: training regime and evaluation setting, first-version era (<=2023) vs 2024-2026.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
S = json.loads((HERE / "outputs" / "model_stats.json").read_text(encoding="utf-8"))
C1, C2, C3, C4 = "#E07B00", "#D9A900", "#9C3F00", "#7D6200"
FAM = {"NonTransformer": ("Non-Transformer", "#A8A096"), "EncoderOnly": ("Encoder-only", C1),
       "EncoderDecoder": ("Encoder-decoder", C3), "DecoderOnly": ("Decoder-only", C2)}
plt.rcParams.update({"font.size": 10, "axes.titlesize": 10.5, "axes.edgecolor": "#8C847B",
                     "xtick.color": "#8C847B", "ytick.color": "#8C847B"})


def tidy(ax, axis="x"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis=axis, color="#E8E3DC", linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def hbars(ax, items, color, total_label):
    labels = [a for a, _ in items][::-1]
    vals = [b for _, b in items][::-1]
    ax.barh(range(len(vals)), vals, color=color, height=0.65)
    for i, v in enumerate(vals):
        ax.text(v + 0.5, i, str(v), va="center", fontsize=8.5)
    ax.set_yticks(range(len(vals)))
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel(total_label)
    tidy(ax)


# ---- datasets
d = S["datasets"]
top = [x for x, _ in d["top_eval"][:15]]
ev, tr = dict(d["top_eval"]), dict(d["top_train"])
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.8), gridspec_kw={"width_ratios": [1.5, 1]})
y = range(len(top))
a.barh([i + 0.2 for i in y], [ev.get(x, 0) for x in top], height=0.4, color=C1, label="evaluated on")
a.barh([i - 0.2 for i in y], [tr.get(x, 0) for x in top], height=0.4, color=C2, label="trained on")
a.set_yticks(list(y))
a.set_yticklabels(top, fontsize=9)
a.invert_yaxis()
a.set_xlabel(f"Model papers (of {d['papers_with_eval']} with evaluation datasets coded)")
a.set_title("(a) The 15 datasets most used for evaluation")
a.legend(frameon=False, fontsize=8.5, loc="lower right")
tidy(a)
div = S["relation_diversity_max_bin"]
labs = {"0": "< 10", "1": "10–99", "2": "100–999", "3": "1,000–9,999", "4": "10,000–99,999", "5": "≥ 100,000"}
keys = sorted(div, key=int)
b.bar(range(len(keys)), [div[k_] for k_ in keys], color=C3, width=0.65)
for i, k_ in enumerate(keys):
    b.text(i, div[k_] + 1, str(div[k_]), ha="center", fontsize=9)
b.set_xticks(range(len(keys)))
b.set_xticklabels([labs[k_] for k_ in keys])
b.set_xlabel("Relation types of the largest evaluation dataset")
b.set_ylabel("Model papers")
b.set_title(f"(b) Schema size faced by models (n = {S['relation_diversity_models']})")
tidy(b, "y")
save(fig, "fig_models_datasets")

# ---- tasks and inputs
TL = {"RI": "Relation identification", "RC": "Relation classification", "RE": "End-to-end relation extraction",
      "NER": "Named entity recognition", "CR": "Coreference resolution", "EL": "Entity linking",
      "QA": "Question answering", "MD": "Mention detection", "ET": "Entity typing",
      "EvidenceExtraction": "Evidence extraction", "EventExtraction": "Event extraction", "OpenRE": "Open RE", "G2T": "Graph-to-text"}
tasks = sorted(((TL[t], n) for t, n in S["tasks"]["counts"].items() if t in TL and n >= 2), key=lambda x: -x[1])
IL = {"Text": "Text", "GoldEntities": "Gold entity spans", "NER": "Predicted entities (NER)", "RelationDescriptions": "Relation descriptions",
      "Image": "Image", "DependencyParse": "Dependency parse", "Embedding": "Pre-computed embeddings", "POS": "POS tags",
      "EntityTypes": "Entity types", "Graph": "Graph", "KGSubgraph": "KG subgraph", "Rules": "Rules"}
inputs = sorted(((IL[t], n) for t, n in S["inputs"]["counts"].items() if t in IL), key=lambda x: -x[1])
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.6))
hbars(a, tasks, C1, f"Model papers (of {S['tasks']['coded']} coded)")
a.set_title("(a) Tasks (RE ⇒ RC ⇒ RI)")
hbars(b, inputs, C3, f"Model papers (of {S['inputs']['coded']} coded)")
b.set_title("(b) Inputs at inference time")
save(fig, "fig_models_tasks_inputs")

# ---- architectures
by = S["backbone"]["by_year"]
years = [y_ for y_ in sorted(by, key=int) if int(y_) >= 2019]
fig = plt.figure(figsize=(12, 8.2))
a = fig.add_subplot(2, 2, 1)
bottom = [0] * len(years)
for f, (lab, col) in FAM.items():
    vals = [by[y_].get(f, 0) for y_ in years]
    a.bar(range(len(years)), vals, bottom=bottom, color=col, label=lab, width=0.7, edgecolor="white", linewidth=0.8)
    bottom = [x + v for x, v in zip(bottom, vals)]
a.set_xticks(range(len(years)))
a.set_xticklabels(years)
a.set_ylabel("Model papers")
a.set_title(f"(a) Backbone family by year (n = {S['backbone']['coded']}; a paper may use several)")
a.legend(frameon=False, fontsize=8.5)
tidy(a, "y")
b = fig.add_subplot(2, 2, 2)
per = S["components_by_period"]
periods = [p_ for p_ in ("≤2020", "2021–23", "2024–26") if p_ in per]
grp_col = {"text": C1, "graph": C3, "repr": C4, "other": "#A8A096"}
comps = {}
for p_ in periods:
    for kk, n in per[p_].items():
        comps[kk] = comps.get(kk, 0) + n
top_c = [kk for kk, _ in sorted(comps.items(), key=lambda x: -x[1])[:12]]
x = range(len(top_c))
w = 0.27
for i, p_ in enumerate(periods):
    b.bar([j + (i - 1) * w for j in x], [per[p_].get(kk, 0) for kk in top_c], width=w,
          color=["#FBE3C7", "#F2C99A", C1][i], label=p_)
b.set_xticks(list(x))
b.set_xticklabels([kk.split(":")[1] + ("*" if kk.startswith("graph") else "") for kk in top_c], rotation=45, ha="right", fontsize=8.5)
for lbl, kk in zip(b.get_xticklabels(), top_c):
    lbl.set_color(grp_col[kk.split(":")[0]])
b.set_ylabel("Model papers")
b.set_title("(b) Task-specific components by period\n(orange: text-based, brown*: graph-based, ochre: representation)")
b.legend(frameon=False, fontsize=8.5, title="period", title_fontsize=8.5)
tidy(b, "y")
c = fig.add_subplot(2, 1, 2)
ptm = [(n, v) for n, v in S["ptm"]["top"] if n not in ("None", "spaCy")][:20]
c.bar(range(len(ptm)), [v for _, v in ptm], color=C1, width=0.65)
for i, (_, v) in enumerate(ptm):
    c.text(i, v + 0.8, str(v), ha="center", fontsize=8.5)
c.set_xticks(range(len(ptm)))
c.set_xticklabels([n for n, _ in ptm], rotation=45, ha="right", fontsize=9)
c.set_ylabel("Model papers")
c.set_title(f"(c) The 20 most used pre-trained models and embeddings (n = {S['ptm']['coded']} coded papers)")
tidy(c, "y")
save(fig, "fig_models_architectures")

# ---- training
RL = {"FineTuning": "Fine-tuning", "PEFT": "PEFT", "ContrastiveTraining": "Contrastive training",
      "NoTraining": "No training (prompting)", "ContinuedPretraining": "Continued pre-training", "FromScratch": "From scratch",
      "ContinualLearning": "Continual learning", "SelfTraining": "Self-training", "InstructionTuning": "Instruction tuning",
      "ReinforcementLearning": "Reinforcement learning", "Supervised": "Supervised", "FewShot": "Few-shot",
      "ZeroShot": "Zero-shot", "InContextLearning": "In-context learning", "CrossDomain": "Cross-domain", "CrossLingual": "Cross-lingual"}
reg = S["regime_by_period"]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
for ax, keys, title in ((axes[0], [k_ for k_ in RL if k_ in S["training_regime"]["counts"]], "(a) Training regime"),
                        (axes[1], [k_ for k_ in RL if k_ in S["eval_setting"]["counts"]], "(b) Evaluation setting")):
    keys = sorted(keys, key=lambda k_: -(reg.get("≤2023", {}).get(k_, 0) + reg.get("2024–26", {}).get(k_, 0)))
    yy = range(len(keys))
    ax.barh([i - 0.2 for i in yy], [reg.get("≤2023", {}).get(k_, 0) for k_ in keys], height=0.4, color="#F2C99A", label="2019–2023")
    ax.barh([i + 0.2 for i in yy], [reg.get("2024–26", {}).get(k_, 0) for k_ in keys], height=0.4, color=C2, label="2024–2026")
    ax.set_yticks(list(yy))
    ax.set_yticklabels([RL[k_] for k_ in keys], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("Model papers")
    ax.set_title(title)
    tidy(ax)
axes[0].legend(frameon=False, fontsize=8.5, loc="lower right")
save(fig, "fig_models_training")
