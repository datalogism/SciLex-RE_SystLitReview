"""Entity and relation scores: entity (NER) vs relation (RE) F1, and gold entities (RC) vs end-to-end (RE).

    <annotation_metrics venv>/python -I 13_ner_re.py

(a, b) NER vs RE: an entity F1 and a relation F1 read in the same table row of the same paper (same system,
    dataset and setting), test or unspecified split (data/results_records.jsonl). When a row gives a strict
    (RE+) and a boundaries relation F1, the strict one is used. Pairing within a row is reliable; the values
    were not checked one by one.
(c) RC vs RE: per dataset, best result with gold entities (relation classification) vs best end-to-end result,
    from checked values only (RC_RE below, with sources); within-paper pairs are rare (SciREX, HacRED).
Outputs: outputs/ner_re_pairs.csv, outputs/fig_ner_re.pdf/.png
"""

from __future__ import annotations

import csv
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT, DATA = HERE / "outputs", HERE / "data"
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"
NAMES = {"ace2005": "ACE05", "ace05": "ACE05", "ace": "ACE05", "ace2004": "ACE04", "scierc": "SciERC", "conll04": "CoNLL04",
         "ade": "ADE", "docred": "DocRED (end-to-end)", "dwie": "DWIE", "nyt": "NYT", "synthie": "SynthIE"}
HIGHLIGHT = {"SciERC": "#E07B00", "ACE05": "#D9A900", "CoNLL04": "#9C3F00"}  # slots 1-3; others grey

# (dataset, best score with gold entities, system, best end-to-end score, system, source note)
RC_RE = [
    ("SciREX (4-ary)", 65.4, "DORE-LED (component-wise, gold input)", 6.9, "DORE-LED (end-to-end)", "same paper, same table"),
    ("DocRED", 65.11, "SAIS (gold entities; test)", 47.1, "REBEL (end-to-end)", "checked in the papers"),
    ("SciERC", 69.0, "GPT-RE (gold entity pairs)", 53.2, "PL-Marker (boundaries)", "checked in the papers"),
    ("ACE05", 79.05, "A-GCN (gold entities)", 73.0, "PL-Marker (boundaries)", "checked in the papers"),
    ("HacRED (human)", 94.59, "human, relation classification", 87.31, "human, end-to-end", "same paper, same table"),
]


def norm(x):
    return re.sub(r"[\s\-_.()]", "", (x or "").lower())


def kind(metric: str, setting: str):
    t = f"{metric} {setting}".lower()
    if re.search(r"coref|prec|recall|\brec\b|\bp\b|\br\b|hits|mrr", t):
        return None
    if not re.search(r"f1|f-?score|\bf\b", t):
        return None
    if re.search(r"\bner\b|entity|\bent\b|f1,?e\b|\(e\)|\bmention", t):
        return "ner"
    if re.search(r"rel\+|re\+|strict|\(er\)", t):
        return "re_strict"
    if re.search(r"relation|\brel\b|\bre\b|f1,?m|triple", t):
        return "re"
    return None


def main() -> None:
    R = [json.loads(l) for l in (DATA / "results_records.jsonl").open(encoding="utf-8")]
    g = defaultdict(dict)
    for r in R:
        if r["split"].strip().lower() in ("dev", "validation") or not isinstance(r["value"], (int, float)):
            continue
        k = kind(r["metric"], r["setting"])
        if not k:
            continue
        setting = re.sub(r"entity|relation|ner|\bre\b", "", r["setting"].lower()).strip()
        v = r["value"] * 100 if 0 < r["value"] <= 1 else r["value"]
        if not 0 < v <= 100:
            continue
        key = (r["paper_key"], r["table"], r["system"], norm(r["dataset"]), setting)
        g[key][k] = max(v, g[key].get(k, 0))
    pairs, seen = [], set()
    for (paper, tab, system, ds, setting), v in g.items():
        rel = v.get("re_strict", v.get("re"))
        if "ner" in v and rel is not None and rel <= 100:
            name = NAMES.get(ds, ds)
            d = (system, name, round(v["ner"], 1), round(rel, 1))
            if d in seen:
                continue
            seen.add(d)
            pairs.append(dict(paper_key=paper, system=system, dataset=name, ner=round(v["ner"], 2), re=round(rel, 2),
                              strict="re_strict" in v, ratio=round(rel / v["ner"], 3)))
    pairs = [p for p in pairs if p["re"] <= p["ner"] + 5]  # a relation F1 far above the entity F1 is a mislabel
    with (OUT / "ner_re_pairs.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(pairs[0]))
        w.writeheader()
        w.writerows(pairs)
    by = defaultdict(list)
    for p in pairs:
        by[p["dataset"]].append(p)
    order = sorted([d for d, ps in by.items() if len(ps) >= 5 and len({p["paper_key"] for p in ps}) >= 2],
                   key=lambda d: statistics.median(p["ratio"] for p in by[d]))

    # Two dumbbell panels with one encoding: grey circle = upper reference, orange square = with predicted
    # entities; the gap (in F1 points) is written in a fixed right-hand column.
    REF, MAIN = "#5E5852", "#E07B00"  # palette of the article's figures (reference, main series)
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 7, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    rows_a = []
    for d in order:
        ps = by[d]
        rows_a.append((d, statistics.median(p["ner"] for p in ps), statistics.median(p["re"] for p in ps),
                       f"{len(ps)} pairs, {len({p['paper_key'] for p in ps})} papers"))
    rows_a.sort(key=lambda r: r[1] - r[2])
    short = {"HacRED (human)": "human annotators, same paper", "SciREX (4-ary)": "DORE-LED, same paper"}
    rows_b = [(ds, gold, e2e, short.get(ds, f"{gsys.split(' (')[0]} vs {esys.split(' (')[0]}"))
              for ds, gold, gsys, e2e, esys, _ in RC_RE]
    rows_b.sort(key=lambda r: r[1] - r[2])
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.0, 4.9), sharex=True,
                               gridspec_kw={"height_ratios": [len(rows_a), len(rows_b)], "hspace": 0.55})
    panels = ((a, rows_a, f"(a) Entity F1 vs relation F1 of the same system (median per dataset; "
                          f"{len(pairs)} pairs from {len({p['paper_key'] for p in pairs})} papers)",
               ("entity F1 (NER)", "relation F1, same table row")),
              (b, rows_b, "(b) Best result with gold entities vs best end-to-end result (values checked in the papers)",
               ("gold entities given (relation classification)", "entities predicted (end-to-end)")))
    for ax, rows, title, (lab_ref, lab_main) in panels:
        for i, (name, ref, main, note) in enumerate(rows):
            ax.plot([main, ref], [i, i], color=GRID, lw=3, solid_capstyle="round", zorder=1)
            ax.scatter(ref, i, s=34, marker="o", color=REF, edgecolor="white", linewidth=0.8, zorder=3)
            ax.scatter(main, i, s=34, marker="s", color=MAIN, edgecolor="white", linewidth=0.8, zorder=3)
            ax.text(103, i, f"\N{MINUS SIGN}{ref - main:.0f} pts", va="center", fontsize=7, color=INK, weight="bold")
            ax.text(117, i, note, va="center", fontsize=6, color=INK2)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([r[0] for r in rows])
        ax.invert_yaxis()
        ax.set_ylim(len(rows) - 0.5, -0.9)
        ax.set_xlim(0, 100)
        ax.set_xticks(range(0, 101, 20))
        ax.grid(axis="x", color=GRID, lw=0.4)
        ax.tick_params(axis="y", length=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.set_title(title, loc="left", fontsize=7.4, color=INK, pad=14)
        h = [plt.Line2D([], [], ls="", marker="o", ms=5, color=REF, label=lab_ref),
             plt.Line2D([], [], ls="", marker="s", ms=5, color=MAIN, label=lab_main)]
        ax.legend(handles=h, loc="lower left", bbox_to_anchor=(0, 0.98), ncol=2, frameon=False, fontsize=6.3,
                  handletextpad=0.3, columnspacing=1.2, borderaxespad=0)
        ax.text(103, -0.95, "loss", fontsize=6.3, color=MUTED, va="center")
    b.set_xlabel("F1 (points)")
    b.tick_params(axis="x", labelbottom=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_ner_re.{ext}", dpi=200, bbox_inches="tight")
    print(f"{len(pairs)} NER/RE pairs from {len({p['paper_key'] for p in pairs})} papers")
    for d in order:
        rs = [p["ratio"] for p in by[d]]
        print(f"  {d:22} n={len(rs):3}  median RE/NER = {statistics.median(rs):.2f}  median NER {statistics.median(p['ner'] for p in by[d]):.1f}"
              f"  median RE {statistics.median(p['re'] for p in by[d]):.1f}  papers {len({p['paper_key'] for p in by[d]})}")


if __name__ == "__main__":
    main()
