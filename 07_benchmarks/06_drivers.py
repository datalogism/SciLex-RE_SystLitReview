"""What goes with saturation? Benchmark properties vs saturation index (Section 7.3; after Akhtar et al. 2026).

    <annotation_metrics venv>/python -I 06_drivers.py     # after 02_saturation.py --source records

Akhtar et al. (ICML 2026, Sec. 4) relate the saturation index of 60 LLM benchmarks to their age (months since
release), test-set size, adoption, curation (expert vs crowd), language, output format and documented quality
issues; age and test size are the most consistent predictors. We describe the same properties for the RE
configurations of Table 13. With 23 configurations (four of them FewRel settings), the analysis is descriptive:
Spearman correlations with a permutation p-value, and S per group.

PROPS: one row per configuration. Release year: year of the paper that released the evaluated test set (the RE
split for NYT24/WebNLG). Test labels: who produced the gold labels of the test set ("expert": trained annotators
or task organisers; "crowd": crowd workers or annotators checking candidates; "automatic": distant supervision
or labels derived from a knowledge base). Correction: a corrected version or an error audit of the test set is
documented (TACREV/Re-TACRED, Re-DocRED, NYT-H). Language: every configuration is English only.
Outputs: outputs/drivers.csv, outputs/drivers_summary.txt, outputs/fig_drivers.pdf/.png
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
SNAPSHOT = 2026.9  # date of the analysis (November 2026)

# config: release year, test labels, output format, granularity, domain, documented correction, source note
PROPS = {
    "NYT24-exact": (2018, "automatic", "triples", "sentence", "news", True, "Zeng et al. 2018 split of Riedel et al. 2010 (distant supervision); NYT-H audit"),
    "NYT24-partial": (2018, "automatic", "triples", "sentence", "news", True, "idem"),
    "NYT29": (2019, "automatic", "triples", "sentence", "news", True, "Takanobu et al. 2019 (NYT10 of Riedel et al., distant supervision)"),
    "NYT11-HRL": (2019, "expert", "triples", "sentence", "news", False, "test set of Hoffmann et al. 2011, manually annotated"),
    "WebNLG-exact": (2018, "crowd", "triples", "sentence", "encyclopedic", False, "Gardent et al. 2017: crowd-written texts verbalising DBpedia triples; RE split Zeng et al. 2018"),
    "WebNLG-partial": (2018, "crowd", "triples", "sentence", "encyclopedic", False, "idem"),
    "TACRED": (2017, "crowd", "classification", "sentence", "news", True, "Zhang et al. 2017, Mechanical Turk; TACREV, Re-TACRED"),
    "SemEval2010T8": (2010, "expert", "classification", "sentence", "web", False, "Hendrickx et al. 2010, annotated by the organisers"),
    "ChemProt": (2017, "expert", "classification", "document", "biomedical", False, "BioCreative VI (Krallinger et al. 2017), expert curators"),
    "DDI": (2013, "expert", "classification", "sentence", "biomedical", False, "Segura-Bedmar et al. 2013, expert annotators"),
    "DocRED": (2019, "crowd", "document facts", "document", "encyclopedic", True, "Yao et al. 2019, annotators checking recommended candidates; Re-DocRED"),
    "DocRED-DS": (2019, "crowd", "document facts", "document", "encyclopedic", True, "same test set as DocRED"),
    "Re-DocRED": (2022, "expert", "document facts", "document", "encyclopedic", False, "Tan et al. 2022, re-annotation by the authors' annotators"),
    "CDR": (2016, "expert", "document facts", "document", "biomedical", False, "Li et al. 2016, MeSH indexers / curators"),
    "GDA": (2019, "automatic", "document facts", "document", "biomedical", False, "Wu et al. 2019, aligned with DisGeNET (distant supervision)"),
    "ACE2005": (2006, "expert", "end-to-end", "sentence", "news", False, "LDC 2006 (ACE 2005), LDC annotators"),
    "CoNLL04": (2004, "expert", "end-to-end", "sentence", "news", False, "Roth & Yih 2004"),
    "SciERC": (2018, "expert", "end-to-end", "document", "scientific", False, "Luan et al. 2018, domain-expert annotators"),
    "ADE": (2012, "expert", "end-to-end", "sentence", "biomedical", False, "Gurulingappa et al. 2012"),
    "FewRel-5w1s": (2018, "crowd", "few-shot accuracy", "sentence", "encyclopedic", False, "Han et al. 2018, distant candidates checked by annotators"),
    "FewRel-5w5s": (2018, "crowd", "few-shot accuracy", "sentence", "encyclopedic", False, "idem"),
    "FewRel-10w1s": (2018, "crowd", "few-shot accuracy", "sentence", "encyclopedic", False, "idem"),
    "FewRel-10w5s": (2018, "crowd", "few-shot accuracy", "sentence", "encyclopedic", False, "idem"),
}
# config: (relation types of the test set, text from Wikipedia (pre-training overlap with BERT/RoBERTa), adoption)
# Relation types: dataset papers (NYT24 24, NYT29 29, NYT11-HRL 12, WebNLG 216 exact / 171 partial (PRGC Table 2),
# TACRED 41, SemEval 9 directed types + Other, ChemProt 5 evaluated classes, DDI 4, DocRED 96, CDR/GDA/ADE 1,
# ACE05 6, CoNLL04 5, SciERC 7, FewRel 20 test relations). Adoption: model or benchmark papers of the release
# coding the dataset in DATASET_EVAL (annotation_metrics/data/release_tags.csv). The SciLEx codes of the dataset
# papers (PRETRAIN_OVERLAP_RISK, NEGATIVE_EXAMPLES, NB_REL_TYPE) are too incomplete here to be used directly.
EXTRA = {"NYT24-exact": (24, False, 21), "NYT24-partial": (24, False, 21), "NYT29": (29, False, 8), "NYT11-HRL": (12, False, 4),
         "WebNLG-exact": (216, False, 13), "WebNLG-partial": (171, False, 13), "TACRED": (41, False, 29),
         "SemEval2010T8": (9, False, 15), "ChemProt": (5, False, 8), "DDI": (4, False, 4), "DocRED": (96, True, 25),
         "DocRED-DS": (96, True, 25), "Re-DocRED": (96, True, 6), "CDR": (1, False, 14), "GDA": (1, False, 10),
         "ACE2005": (6, False, 16), "CoNLL04": (5, False, 8), "SciERC": (7, False, 12), "ADE": (1, False, 11),
         "FewRel-5w1s": (20, True, 25), "FewRel-5w5s": (20, True, 25), "FewRel-10w1s": (20, True, 25), "FewRel-10w5s": (20, True, 25)}
LABEL_COL = {"expert": "#E07B00", "crowd": "#D9A900", "automatic": "#9C3F00"}  # categorical slots 1-3
FORMAT_MARK = {"triples": "o", "end-to-end": "s", "classification": "^", "document facts": "D", "few-shot accuracy": "v"}
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"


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
    return num / den


def perm_p(x, y, n=20000, seed=13):
    rnd = random.Random(seed)
    obs = abs(spearman(x, y))
    yy = list(y)
    hit = 0
    for _ in range(n):
        rnd.shuffle(yy)
        hit += abs(spearman(x, yy)) >= obs - 1e-12
    return (hit + 1) / (n + 1)


def main() -> None:
    res = {r["config"]: r for r in json.load((OUT / "saturation_records.json").open(encoding="utf-8")) if "S" in r}
    rows = []
    for c, (year, labels, fmt, gran, dom, corr, src) in PROPS.items():
        r = res[c]
        rows.append(dict(config=c, S=round(r["S"], 3), S_k3=round(r["S_k3"], 3), status=r["status"], age_years=round(SNAPSHOT - year, 1),
                         release_year=year, n_test=int(r["n"]), m=r["m"], test_labels=labels, output_format=fmt, granularity=gran,
                         domain=dom, documented_correction=corr, language="English", s1=r["s1"], plateau=r["plateau_year"],
                         n_relation_types=EXTRA[c][0], wikipedia_text=EXTRA[c][1], adoption=EXTRA[c][2], source=src))
    with (OUT / "drivers.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # FewRel: four settings of one benchmark; correlations also computed with one FewRel row (5-way 1-shot)
    one = [r for r in rows if not r["config"].startswith("FewRel") or r["config"] == "FewRel-5w1s"]
    L = ["Saturation index S (alpha = 0.5, k = 5) vs benchmark properties, 23 RE configurations (Table 13).",
         "Spearman rho, permutation p (20,000 shuffles); in brackets: FewRel counted once (20 configurations).", ""]
    for name, f in (("age (years since release)", lambda r: r["age_years"]), ("log test size", lambda r: math.log(r["n_test"])),
                    ("number of systems m", lambda r: r["m"]), ("log relation types", lambda r: math.log(r["n_relation_types"])),
                    ("adoption (papers)", lambda r: r["adoption"]), ("best score s1", lambda r: r["s1"])):
        for key in ("S", "S_k3"):
            rho, p = spearman([f(r) for r in rows], [r[key] for r in rows]), perm_p([f(r) for r in rows], [r[key] for r in rows])
            rho1, p1 = spearman([f(r) for r in one], [r[key] for r in one]), perm_p([f(r) for r in one], [r[key] for r in one])
            L.append(f"{name:28} vs {key:5}: rho = {rho:+.2f} (p = {p:.3f})   [{rho1:+.2f}, p = {p1:.3f}]")
    L.append("")
    for dim in ("test_labels", "output_format", "granularity", "domain", "documented_correction", "wikipedia_text"):
        L.append(f"S by {dim}:")
        groups = {}
        for r in rows:
            groups.setdefault(str(r[dim]), []).append(r)
        for g, rs in sorted(groups.items(), key=lambda kv: -sum(x["S"] for x in kv[1]) / len(kv[1])):
            ss = sorted(x["S"] for x in rs)
            med = ss[len(ss) // 2] if len(ss) % 2 else (ss[len(ss) // 2 - 1] + ss[len(ss) // 2]) / 2
            stag = sum(x["S"] >= 0.7 for x in rs)
            L.append(f"  {g:18} n={len(rs):2}  mean S = {sum(ss) / len(ss):.2f}  median = {med:.2f}  S >= 0.7: {stag}/{len(rs)}  "
                     f"mean age = {sum(x['age_years'] for x in rs) / len(rs):.1f} y")
        L.append("")
    (OUT / "drivers_summary.txt").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))

    # figure: (a) S vs age, (b) S vs test size, (c) S by test labels, (d) S by output format
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 7, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    fig, ax = plt.subplots(2, 2, figsize=(7.2, 5.4))
    for a in ax.flat:
        a.axhspan(0.7, 1.05, color="#F3F2EF", lw=0, zorder=0)
        a.axhline(0.3, color=GRID, lw=0.6, zorder=0)
        a.set_ylim(-0.05, 1.05)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)
    short = {"NYT24-exact": "NYT", "NYT24-partial": "NYT*", "NYT29": "NYT10-HRL", "NYT11-HRL": "NYT11", "WebNLG-exact": "WebNLG",
             "WebNLG-partial": "WebNLG*", "SemEval2010T8": "SemEval", "DocRED-DS": "DocRED+DS", "FewRel-5w1s": "FewRel",
             "ACE2005": "ACE05", "Re-DocRED": "Re-DocRED"}
    for r in rows:
        kw = dict(s=30, marker=FORMAT_MARK[r["output_format"]], color=LABEL_COL[r["test_labels"]], edgecolors="white", lw=0.6, zorder=3)
        ax[0][0].scatter(r["age_years"], r["S"], **kw)
        ax[0][1].scatter(r["n_test"], r["S"], **kw)
    import importlib.util
    spec = importlib.util.spec_from_file_location("fig03", HERE / "03_figure.py")
    fig03 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fig03)
    fig03.INK = INK2
    ax[0][0].set_xlim(3, 25)
    fig03.place_labels(ax[0][0], [(r["age_years"], r["S"], short.get(r["config"], r["config"])) for r in rows
                                  if not r["config"].startswith("FewRel") or r["config"] == "FewRel-5w1s"], fig)
    ax[0][0].set_xlabel("Benchmark age (years since release of the test set)")
    ax[0][0].set_ylabel("Saturation index $S$")
    ax[0][1].set_xscale("log")
    ax[0][1].set_xlabel("Test-set size $n$ (gold units, log scale)")
    rnd = random.Random(1)
    for a, dim, order in ((ax[1][0], "test_labels", ["expert", "crowd", "automatic"]),
                          (ax[1][1], "output_format", ["classification", "end-to-end", "document facts", "triples", "few-shot accuracy"])):
        for i, g in enumerate(order):
            rs = [r for r in rows if r[dim] == g]
            for r in rs:
                a.scatter(i + rnd.uniform(-0.15, 0.15), r["S"], s=24, marker=FORMAT_MARK[r["output_format"]],
                          color=LABEL_COL[r["test_labels"]], edgecolors="white", lw=0.5, zorder=3)
            mean = sum(r["S"] for r in rs) / len(rs)
            a.plot([i - 0.3, i + 0.3], [mean, mean], color=INK, lw=1.2, zorder=4)
        a.set_xticks(range(len(order)))
        names = {"classification": "classif.", "document facts": "document", "few-shot accuracy": "few-shot"}
        a.set_xticklabels([f"{names.get(g, g)}\n(n={sum(r[dim] == g for r in rows)})" for g in order], fontsize=6.3)
        a.set_xlim(-0.6, len(order) - 0.4)
    ax[1][0].set_ylabel("Saturation index $S$")
    ax[1][0].set_title("(c) by who labelled the test set (bar: mean)", loc="left", fontsize=7.5, color=INK)
    ax[1][1].set_title("(d) by output format (bar: mean)", loc="left", fontsize=7.5, color=INK)
    ax[0][0].set_title("(a) age", loc="left", fontsize=7.5, color=INK)
    ax[0][1].set_title("(b) test-set size", loc="left", fontsize=7.5, color=INK)
    h = [plt.Line2D([], [], ls="", marker="o", ms=5, color=c, label=f"test labels: {k}") for k, c in LABEL_COL.items()]
    h += [plt.Line2D([], [], ls="", marker=m, ms=5, color=MUTED, label=k) for k, m in FORMAT_MARK.items()]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, fontsize=6.3, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(h_pad=1.2)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_drivers.{ext}", dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
