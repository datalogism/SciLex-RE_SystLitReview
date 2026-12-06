"""Micro-F1 vs macro-F1 reported for the same result (Section 7.1).

    <annotation_metrics venv>/python -I 12_micro_macro.py

Pairs: a micro-F1 and a macro-F1 read in the same table of the same paper, for the same system, dataset, version
and setting (data/results_records.jsonl; test or unspecified split; entity/NER scores excluded). Both values
come from the same table row, so the pairing is reliable even though the values were not checked one by one.
Outputs: outputs/micro_macro_pairs.csv, outputs/fig_micro_macro.pdf/.png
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
NAMES = {"semeval": "SemEval-2010 T8", "semeval2018": "SemEval-2018 T7", "ace2004": "ACE04", "ace2005": "ACE05"}


def norm(x):
    return re.sub(r"[\s\-_.()]", "", (x or "").lower())


def kind(metric: str):
    m = metric.lower()
    if re.search(r"entity|ner|coref|prec|recall|\brec\b|\bp\b|\br\b", m):
        return None
    if re.search(r"f1|f-?score|\bf\b", m):
        if "micro" in m:
            return "micro"
        if "macro" in m:
            return "macro"
    return None


def main() -> None:
    R = [json.loads(l) for l in (DATA / "results_records.jsonl").open(encoding="utf-8")]
    title = {r["paper_key"]: r for r in csv.DictReader((DATA / "results_papers.csv").open(encoding="utf-8"))}
    groups = defaultdict(dict)
    for r in R:
        if r["split"].strip().lower() in ("dev", "validation") or not isinstance(r["value"], (int, float)):
            continue
        k = kind(r["metric"])
        rest = re.sub(r"micro|macro|[-_ ]", "", r["metric"].lower())
        if not k or re.search(r"entity", r["setting"], re.I) or rest.endswith("e"):  # "F1-Micro E": entity column
            continue
        v = r["value"] * 100 if 0 < r["value"] <= 1 else r["value"]
        key = (r["paper_key"], r["source"], r["table"], r["system"], r["dataset"], r["version"], r["setting"], rest)
        groups[key][k] = v
    pairs = []
    seen = set()
    for (paper, src, tab, system, ds, ver, setting, rest), v in groups.items():
        if "micro" in v and "macro" in v:
            d = (paper, system, norm(ds), setting, round(v["micro"], 2), round(v["macro"], 2))
            if d in seen:
                continue
            seen.add(d)
            pairs.append(dict(paper_key=paper, paper=title[paper]["title"][:80], year=title[paper]["year"], system=system,
                              dataset=NAMES.get(norm(ds), ds), setting=setting, micro=round(v["micro"], 2), macro=round(v["macro"], 2),
                              diff=round(v["micro"] - v["macro"], 2)))
    with (OUT / "micro_macro_pairs.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(pairs[0]))
        w.writeheader()
        w.writerows(pairs)

    by = defaultdict(list)
    for p in pairs:
        by[p["dataset"]].append(p)
    order = sorted([d for d, ps in by.items() if len(ps) >= 5], key=lambda d: -statistics.median(p["diff"] for p in by[d]))
    MAIN, REF = "#E07B00", "#5E5852"  # palette of the article's figures (main series, reference)
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 7, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.5), gridspec_kw={"width_ratios": [1, 1.2], "wspace": 0.3})
    # (a) every pair; the shaded zone is where micro-F1 exceeds macro-F1
    a.fill_between([0, 100], [0, 0], [0, 100], color="#F6EEE4", zorder=0, lw=0)
    a.plot([0, 100], [0, 100], color=REF, lw=0.8, ls="--", zorder=1)
    a.scatter([p["micro"] for p in pairs], [p["macro"] for p in pairs], s=11, color=MAIN, alpha=0.65,
              edgecolor="white", linewidth=0.3, zorder=2)
    above = sum(p["diff"] > 0 for p in pairs)
    a.text(97, 4, f"micro > macro\n{above} of {len(pairs)} pairs", fontsize=6.5, color=INK2, ha="right", va="bottom")
    a.text(4, 96, "macro > micro", fontsize=6.5, color=MUTED, ha="left", va="top")
    a.set_xlim(0, 100)
    a.set_ylim(0, 100)
    a.set_aspect("equal")
    a.set_xlabel("Micro-F1")
    a.set_ylabel("Macro-F1 of the same result")
    a.set_title(f"(a) {len(pairs)} pairs from {len({p['paper_key'] for p in pairs})} papers", loc="left", fontsize=7.5, color=INK)
    for sp in ("top", "right"):
        a.spines[sp].set_visible(False)
    # (b) per dataset: pairs (dots), median (bar), and a fixed column with the median and the evidence behind it
    xmax = max(max(p["diff"] for p in by[d]) for d in order)
    b.axvspan(-5, 0, color="#F3F2EF", zorder=0, lw=0)
    for i, d in enumerate(order):
        ds = [p["diff"] for p in by[d]]
        npap = len({p["paper_key"] for p in by[d]})
        b.scatter(ds, [i] * len(ds), s=11, color=MAIN, alpha=0.55, edgecolor="white", linewidth=0.3, zorder=2)
        med = statistics.median(ds)
        b.plot([med, med], [i - 0.32, i + 0.32], color=REF, lw=1.8, zorder=3, solid_capstyle="butt")
        b.text(1.1, i, f"{med:+.1f}", transform=b.get_yaxis_transform(), va="center", ha="right", fontsize=7, color=INK, weight="bold")
        b.text(1.12, i, f"{len(ds)} pairs, {npap} paper{'s' if npap > 1 else ''}", transform=b.get_yaxis_transform(), va="center", fontsize=6,
               color=INK2 if npap > 1 else MUTED)
    b.text(1.1, -0.9, "median", transform=b.get_yaxis_transform(), va="center", ha="right", fontsize=6.3, color=MUTED)
    b.axvline(0, color=REF, lw=0.6)
    b.set_xlim(-5, xmax + 2)
    b.set_xticks([x for x in range(0, int(xmax) + 1, 10)])
    b.set_yticks(range(len(order)))
    b.set_yticklabels(order)
    b.set_ylim(len(order) - 0.5, -1.3)
    b.set_xlabel("Micro-F1 minus macro-F1 (points; bar: median)")
    b.set_title("(b) Gap per dataset (at least 5 pairs)", loc="left", fontsize=7.5, color=INK)
    b.grid(axis="x", color=GRID, lw=0.4)
    b.tick_params(axis="y", length=0)
    for sp in ("top", "right", "left"):
        b.spines[sp].set_visible(False)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_micro_macro.{ext}", dpi=200, bbox_inches="tight")
    alld = [p["diff"] for p in pairs]
    print(f"{len(pairs)} pairs, {len({p['paper_key'] for p in pairs})} papers; median gap {statistics.median(alld):+.2f}; "
          f"micro > macro in {sum(x > 0 for x in alld)}, equal in {sum(x == 0 for x in alld)}, below in {sum(x < 0 for x in alld)}")
    for d in order:
        ds = [p["diff"] for p in by[d]]
        print(f"  {d:18} n={len(ds):3}  median {statistics.median(ds):+.2f}  range [{min(ds):+.1f}, {max(ds):+.1f}]  "
              f"papers {len({p['paper_key'] for p in by[d]})}")


if __name__ == "__main__":
    main()
