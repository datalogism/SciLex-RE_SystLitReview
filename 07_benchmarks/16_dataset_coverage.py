"""Which datasets of the extracted results enter the comparison of Section 7.3 (Appendix table).

    python -I 16_dataset_coverage.py      # after 04_from_records.py; standard library only

For every dataset named in data/results_records.jsonl by at least MIN_PAPERS papers (names merged with ALIASES):
papers and scores extracted, and the evaluation configurations of 04_from_records.py that its test scores reach
(with the number of papers contributing), or the reason why none does (REASON).
Outputs: outputs/dataset_coverage.csv, outputs/tab_dataset_coverage.tex
"""

from __future__ import annotations

import csv
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "outputs"
MIN_PAPERS = 3

spec = importlib.util.spec_from_file_location("fr", HERE / "04_from_records.py")
fr = importlib.util.module_from_spec(spec)
sys.argv = sys.argv[:1]
spec.loader.exec_module(fr)


def n(x: str) -> str:
    return re.sub(r"[^a-z0-9+]", "", (x or "").lower())


# normalised name -> display name (spelling variants of one dataset)
ALIASES = {
    "ace2005": "ACE 2005", "ace05": "ACE 2005", "ace2004": "ACE 2004", "ace04": "ACE 2004",
    "semeval20102010task8": "SemEval-2010 Task 8", "semeval2010task8": "SemEval-2010 Task 8", "semeval": "SemEval-2010 Task 8",
    "nyt10": "NYT10 (Riedel)", "nyt11hrl": "NYT11-HRL", "nyt29": "NYT29 (NYT10-HRL)", "nyt10hrl": "NYT29 (NYT10-HRL)",
    "bc5cdr": "CDR", "cdr": "CDR", "tacredrevisit": "TACREV", "tacrev": "TACREV", "redocred": "Re-DocRED",
    "retacred": "Re-TACRED", "ontonotes50": "OntoNotes", "ontonotes": "OntoNotes", "fewrel20": "FewRel 2.0",
    "wikizsl": "Wiki-ZSL", "mavenere": "MAVEN-ERE", "webnlg+": "WebNLG+",
}
# why a dataset has no configuration, checked against what each paper reports (2026-11-24)
REASON = {
    "CoNLL03": "NER only", "GENIA": "NER (3 papers) and one $n$-ary RE paper", "OntoNotes": "NER and coreference only",
    "SQuAD": "question answering", "TriviaQA": "question answering", "Natural Questions": "question answering",
    "HotpotQA": "question answering", "FEVER": "fact verification", "AIDA": "entity linking",
    "SimpleQuestions": "lifelong (continual) relation detection, accuracy",
    "MATRES": "temporal relations between events", "HiEve": "subevent (hierarchy) relations between events",
    "MAVEN-ERE": "event relations (causal, subevent, coreference)",
    "RAMS": "event argument extraction", "WikiEvents": "event argument extraction",
    "Wiki-ZSL": "zero-shot benchmark (unseen relations, $m$ = 5 to 15)",
    "FewRel 2.0": "few-shot domain adaptation (PubMed test) and none-of-the-above; no configuration defined",
    "Wiki80": r"accuracy, mostly low-resource runs (1 to 100\% of the training data); no configuration defined",
    "DWIE": "two settings, end-to-end (2 papers) and with gold entities (3 papers); no configuration defined",
    "REBEL": "three different setups; the closed-IE setting of GenIE has only 3 systems",
    "WebNLG+": "mostly RDF-to-text generation (BLEU, METEOR); text-to-RDF in 2 papers, different protocols",
    "Drug-Gene-Mutation": "$n$-ary cross-sentence accuracy, several class settings; no configuration defined",
    "Wikikbp": "two protocols (triple F1, distant-supervision P@N), each from 1 or 2 papers",
    "ACE 2004": "end-to-end relation F1 in 5 papers (5-fold cross-validation); no configuration defined",
    "NYT10 (Riedel)": "distant-supervision held-out evaluation (AUC, P@N) in 2 papers; RIN's scores are in an unavailable supplement",
    "ACE": "ACE event argument extraction",
}


def main() -> None:
    R = [json.loads(l) for l in (DATA / "results_records.jsonl").open(encoding="utf-8")]
    title_of = {r["paper_key"]: n(r["title"]) for r in csv.DictReader((DATA / "results_papers.csv").open(encoding="utf-8"))}
    g = defaultdict(lambda: {"papers": set(), "scores": 0, "cfg": Counter(), "cfg_papers": defaultdict(set)})
    for r in R:
        for k in ("dataset", "version", "metric", "setting", "split", "system"):
            r[k] = str(r.get(k) or "")
        raw = fr.PAPER_DATASET.get((r["paper_key"], n(r["dataset"])), r["dataset"])  # e.g. PMEI's NYT10 is NYT29
        name = ALIASES.get(n(raw), raw.strip())
        d = g[name]
        d["papers"].add(title_of.get(r["paper_key"], r["paper_key"]))  # duplicate Zotero items count once
        d["scores"] += 1
        if re.fullmatch(r"(test)?", r["split"].strip().lower()):
            c = fr.assign(r)
            if c:
                d["cfg"][c] += 1
                d["cfg_papers"][c].add(title_of.get(r["paper_key"], r["paper_key"]))
    rows = []
    for name, d in g.items():
        if len(d["papers"]) < MIN_PAPERS:
            continue
        used = sorted(d["cfg_papers"], key=lambda c: -len(d["cfg_papers"][c]))
        cfg_papers = set().union(*d["cfg_papers"].values()) if used else set()
        rows.append(dict(dataset=name, papers=len(d["papers"]), scores=d["scores"], papers_in_config=len(cfg_papers),
                         configurations="; ".join(f"{c} ({len(d['cfg_papers'][c])})" for c in used),
                         reason="" if used else REASON.get(name, "fewer than 4 comparable results")))
    rows.sort(key=lambda r: (-r["papers"], r["dataset"]))
    with (OUT / "dataset_coverage.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    def tex(s: str) -> str:
        return s.replace("_", r"\_").replace("&", r"\&")

    L = ["% Generated by supplementary_files/benchmark_saturation/16_dataset_coverage.py -- do not edit by hand.",
         r"\begin{tabular}{@{}lrrrp{8.2cm}@{}}", r"\toprule",
         r"Dataset & Papers & Scores & Compared & Configurations (papers) or reason left out \\", r"\midrule"]
    for r in rows:
        right = tex(r["configurations"]) if r["configurations"] else r"\textit{" + r["reason"] + "}"
        L.append(rf"{tex(r['dataset'])} & {r['papers']} & {r['scores']:,} & {r['papers_in_config'] or '--'} & {right} \\")
    L += [r"\bottomrule", r"\end{tabular}", ""]
    (OUT / "tab_dataset_coverage.tex").write_text("\n".join(L), encoding="utf-8")
    covered = [r for r in rows if r["configurations"]]
    print(f"{len(rows)} datasets with >= {MIN_PAPERS} papers; {len(covered)} reach a configuration")
    for r in rows:
        print(f"  {r['dataset'][:26]:26} {r['papers']:3} {r['scores']:5} {r['papers_in_config']:3}  {r['configurations'] or r['reason']}")


if __name__ == "__main__":
    main()
