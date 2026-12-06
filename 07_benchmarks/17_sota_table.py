"""State of the art per benchmark and evaluation mode, from the checked results (Section 7.4).

    python -I 17_sota_table.py      # after 04_from_records.py, 02_saturation.py and 14_size_vs_score.py data

(a) Full supervision and (b) few-shot episodes: best result of each configuration among the own-paper or corroborated
    results of outputs/benchmark_records.csv (as in Table 6), with its metric, matching criterion, year and backbone
    (data/system_sizes.csv); a dagger marks a best score that was not checked against its paper.
(c) Less supervision: best checked score per benchmark and amount of supervision (data/supervision_verified.csv);
    starred values use another protocol (comparable = no).
Outputs: outputs/sota.csv, outputs/tab_sota.tex
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "outputs"

MICRO_NOREL = r"micro-F1, no \textit{no\_rel.}"
# configuration -> (group, label, metric, matching)
ROWS = [
    ("Classification (entities given)", "TACRED", "TACRED", MICRO_NOREL, ""),
    ("Classification (entities given)", "TACREV", "TACREV", MICRO_NOREL, ""),
    ("Classification (entities given)", "Re-TACRED", "Re-TACRED", MICRO_NOREL, ""),
    ("Classification (entities given)", "SemEval2010T8", "SemEval-2010 Task 8", "F1 (official: macro)", ""),
    ("Classification (entities given)", "ChemProt", "ChemProt", "micro-F1", ""),
    ("Classification (entities given)", "DDI", "DDI 2013", "micro-F1", ""),
    ("End-to-end (entities predicted)", "ACE2005", "ACE05", "relation micro-F1", "boundaries"),
    ("End-to-end (entities predicted)", "SciERC", "SciERC", "relation micro-F1", "boundaries"),
    ("End-to-end (entities predicted)", "CoNLL04", "CoNLL04", "relation micro-F1", "strict"),
    ("End-to-end (entities predicted)", "ADE", "ADE (10-fold)", "relation macro-F1", "strict"),
    ("End-to-end (entities predicted)", "NYT24-exact", "NYT", "triple micro-F1", "exact"),
    ("End-to-end (entities predicted)", "NYT24-partial", "NYT$^*$", "triple micro-F1", "partial"),
    ("End-to-end (entities predicted)", "NYT29", "NYT10-HRL", "triple micro-F1", "any"),
    ("End-to-end (entities predicted)", "NYT11-HRL", "NYT11-HRL", "triple micro-F1", "any"),
    ("End-to-end (entities predicted)", "WebNLG-exact", "WebNLG", "triple micro-F1", "exact"),
    ("End-to-end (entities predicted)", "WebNLG-partial", "WebNLG$^*$", "triple micro-F1", "partial"),
    ("Document-level (entities given)", "DocRED", "DocRED", "F1", ""),
    ("Document-level (entities given)", "DocRED-IgnF1", "DocRED", "Ign F1", ""),
    ("Document-level (entities given)", "DocRED-DS", "DocRED + distant data", "F1", ""),
    ("Document-level (entities given)", "Re-DocRED", "Re-DocRED", "F1", ""),
    ("Document-level (entities given)", "CDR", "CDR", "F1", ""),
    ("Document-level (entities given)", "GDA", "GDA", "F1", ""),
    ("Few-shot episodes (FewRel, test)", "FewRel-5w1s", "5-way 1-shot", "accuracy", ""),
    ("Few-shot episodes (FewRel, test)", "FewRel-5w5s", "5-way 5-shot", "accuracy", ""),
    ("Few-shot episodes (FewRel, test)", "FewRel-10w1s", "10-way 1-shot", "accuracy", ""),
    ("Few-shot episodes (FewRel, test)", "FewRel-10w5s", "10-way 5-shot", "accuracy", ""),
]
LEVELS = [("zero-shot", "no training"), ("8", "$K$=8"), ("16", "$K$=16"), ("32", "$K$=32"), ("1%", "1\\%"),
          ("10%", "10\\%"), ("full", "full")]
SUP_ROWS = [("TACRED", "TACRED"), ("TACREV", "TACREV"), ("SemEval2010T8", "SemEval-2010 T8"), ("DocRED", "DocRED"),
            ("ADE", "ADE")]


# backbone shown when the size file's entry does not describe the variant of the best result
BACKBONE = {("SciERC", "plmarker"): ("SciBERT", "110M"), ("Re-DocRED", "aarefiner"): ("RoBERTa-large + LLaMA-3-8B", "8B"),
            ("ChemProt", "biobertsslatt"): ("BioBERT ensemble", "330M"), ("DDI", "biobertsslatt"): ("BioBERT ensemble", "330M"),
            ("TACREV", "tcohprompt"): ("masked LM, not stated", ""), ("Re-TACRED", "tcohprompt"): ("masked LM, not stated", "")}


SYSTEM = {"Flan T5 (Large) + GPT-3-generated CoT": "Flan-T5 + GPT-3 explanations", "PL-Marker (BERT/SciBERT)": "PL-Marker",
          "PL-Marker (ALBERT)": "PL-Marker", "A-GCN (BERT) (L + G)": "A-GCN", "AA +Refiner": "AA + Refiner",
          "DORE-BioBART large": "DORE", "LLaMA w/ RE4": "RE4 (LLaMA)", "PMEIBERT": "PMEI", "TDEERBERT": "TDEER"}


def clean_backbone(b: str) -> str:
    b = b.replace("albert-xxlarge-v1", "ALBERT-xxlarge").replace("ALBERT-xxlarge-v1", "ALBERT-xxlarge")
    b = b.replace("BERT-base-uncased", "BERT-base").replace("bert-base-cased", "BERT-base").replace("Cased BERT-base", "BERT-base")
    return b


def tex(s: str) -> str:
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


def short_size(p: str) -> str:
    try:
        x = float(p)
    except (TypeError, ValueError):
        return ""
    return f"{x / 1e9:.0f}B" if x >= 1e9 else f"{x / 1e6:.0f}M"


def main() -> None:
    sizes = {r["key"]: r for r in csv.DictReader((DATA / "system_sizes.csv").open(encoding="utf-8"))}
    res = defaultdict(list)
    for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8")):
        if "unverified" not in r["status"]:
            res[r["config"]].append(r)
    out = []
    for group, cfg, label, metric, match in ROWS:
        rs = res.get(cfg, [])
        if not rs:
            continue
        b = max(rs, key=lambda r: float(r["score"]))
        sz = sizes.get(b["key"], {})
        bb, size = sz.get("backbone", "").split(" (")[0].split(";")[0], short_size(sz.get("params_n", ""))
        bb, size = BACKBONE.get((cfg, b["key"]), (bb, size))
        out.append(dict(group=group, config=cfg, benchmark=label, metric=metric, matching=match, m=len(rs),
                        system=SYSTEM.get(b["model"].strip(), b["model"].strip() or "(unnamed)"), year=b["year"], score=float(b["score"]),
                        checked="checked" in b["status"], backbone=bb, size=size, note=b["note"]))
    with (OUT / "sota.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)

    sup = defaultdict(list)
    for r in csv.DictReader((DATA / "supervision_verified.csv").open(encoding="utf-8")):
        sup[(r["config"], r["level"])].append(r)

    L = ["% Generated by supplementary_files/benchmark_saturation/17_sota_table.py -- do not edit by hand.",
         r"\resizebox{\textwidth}{!}{\begin{tabular}{@{}llllllrr@{}}", r"\toprule",
         r"Benchmark & Metric & Match & Best system & Year & Backbone & Score & $m$ \\", r"\midrule"]
    group = None
    for r in out:
        if r["group"] != group:
            if group is not None:
                L.append(r"\addlinespace")
            L.append(rf"\multicolumn{{8}}{{@{{}}l}}{{\textit{{{r['group']}}}}} \\")
            group = r["group"]
        bb = tex(clean_backbone(r["backbone"])[:30]) + (f" ({r['size']})" if r["size"] else "")
        dag = "" if r["checked"] else r"$^\dagger$"
        L.append(rf"\quad {r['benchmark']} & {r['metric']} & {r['matching']} & {tex(r['system'][:38])} & {r['year']} & "
                 rf"{bb} & {r['score']:.1f}{dag} & {r['m']} \\")
    L += [r"\midrule", r"\multicolumn{8}{@{}l}{\textit{Less supervision: best checked score per amount of training data "
                       r"($K$: labelled examples per relation)}} \\", r"\addlinespace",
          r"\multicolumn{8}{@{}l}{\begin{tabular}{@{}l" + "r" * len(LEVELS) + "@{}}",
          "Benchmark & " + " & ".join(l for _, l in LEVELS) + r" \\"]
    for cfg, label in SUP_ROWS:
        cells = []
        best_full = {r["config"]: r for r in out}.get(cfg)
        for lv, _ in LEVELS:
            if lv == "full" and best_full:  # same value as panel (a): best result under full supervision
                cells.append(f"{best_full['score']:.1f}" + ("" if best_full["checked"] else r"$^\dagger$"))
                continue
            rs = sup.get((cfg, lv), [])
            ok = [r for r in rs if r["comparable"] == "yes"]
            pick = max(ok or rs, key=lambda r: float(r["score"])) if rs else None
            cells.append("--" if pick is None else f"{float(pick['score']):.1f}" + ("" if pick["comparable"] == "yes" else "$^*$"))
        L.append(rf"\quad {label} & " + " & ".join(cells) + r" \\")
    L += [r"\end{tabular}} \\", r"\bottomrule", r"\end{tabular}}", ""]
    (OUT / "tab_sota.tex").write_text("\n".join(L), encoding="utf-8")
    for r in out:
        print(f"{r['config']:16} {r['score']:6.2f} {'ok ' if r['checked'] else 'NOT'} {r['system'][:34]:34} {r['year']} {r['backbone'][:24]:24} {r['size']:5} m={r['m']}")


if __name__ == "__main__":
    main()
