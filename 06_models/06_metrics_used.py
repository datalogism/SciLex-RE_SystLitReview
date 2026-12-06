"""Which evaluation metrics do the papers use, and which are not discussed in Section 7.1?

    python 06_metrics_used.py   -> outputs/metrics_used.csv

Two sources: the V7 code EVAL_METRIC of model and benchmark papers, and the metric names of the
result records extracted from their tables (data/result_records.jsonl), grouped into families by
regex. Counts are numbers of papers.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from codes import get, load_papers

HERE = Path(__file__).resolve().parent
FAMILIES = [  # (family, regex on the metric name, discussed in Section 7.1?)
    ("Ign F1 (DocRED)", r"\bign", True),
    ("Macro-F1", r"macro", True),
    ("Micro / relation F1", r"f-?1|f ?score|f-measure|^f$", True),
    ("Precision", r"^p$|precision|\bprec", True),
    ("Recall", r"^r$|recall", True),
    ("Accuracy", r"acc", False),
    ("AUC / AUC-PR", r"\bauc|pr curve|area under", True),
    ("Precision@N (P@N)", r"p@|p ?@ ?\d|precision@|p@n|top-?\d+ precision", False),
    ("Hits@k / MRR / MR", r"hits|mrr|mean rank|reciprocal", True),
    ("BLEU / ROUGE / METEOR / chrF", r"bleu|rouge|meteor|chrf", True),
    ("BERTScore / embedding similarity", r"bertscore|bert score|bleurt|cosine|similarity", False),
    ("Exact match (EM)", r"exact match|^em$|\bem\b", False),
    ("Human evaluation", r"human|manual|expert", False),
    ("Cost / speed (time, memory, throughput)", r"time|speed|sec|latency|memory|gb|throughput|flops|it/s", False),
    ("Calibration / uncertainty (ECE)", r"ece|calibrat|brier|uncertain", False),
    ("Hallucination / faithfulness / consistency", r"hallucinat|faithful|consisten|valid|conform|well-formed|parse", False),
    ("Forgetting / continual (BWT)", r"forget|bwt|backward transfer", False),
]


def family(m: str) -> str | None:
    ml = m.lower().strip()
    for name, rx, _ in FAMILIES:
        if re.search(rx, ml):
            return name
    return None


def main() -> None:
    papers = {p["key"]: p for p in load_papers()}
    target = {k for k, p in papers.items() if {"models", "benchmarks"} & set(p["types"])}
    by_code = defaultdict(set)
    for k in target:
        for v in get(papers[k], "EVAL_METRIC"):
            by_code[v].add(k)
    by_rec, examples = defaultdict(set), defaultdict(set)
    for line in (HERE / "data" / "result_records.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["paper_key"] not in target or not r.get("metric"):
            continue
        f = family(r["metric"])
        if f:
            by_rec[f].add(r["paper_key"])
            if len(examples[f]) < 6:
                examples[f].add(r["metric"][:40])
    discussed = {n: d for n, _, d in FAMILIES}
    rows = [{"family": f, "discussed_in_7_1": discussed[f], "papers_records": len(by_rec[f]),
             "examples": " | ".join(sorted(examples[f]))} for f in discussed]
    rows.sort(key=lambda r: -r["papers_records"])
    with (HERE / "outputs" / "metrics_used.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"model + benchmark papers: {len(target)}; with EVAL_METRIC coded: {sum(1 for k in target if get(papers[k], 'EVAL_METRIC'))}; "
          f"with result records: {len({k for s in by_rec.values() for k in s})}")
    print("\nEVAL_METRIC codes:", {v: len(s) for v, s in sorted(by_code.items(), key=lambda x: -len(x[1]))})
    print("\nFamilies in the result records (papers):")
    for r in rows:
        print(f"  {r['papers_records']:4d}  {'  ' if r['discussed_in_7_1'] else 'NEW'}  {r['family']:42s} {r['examples'][:110]}")


if __name__ == "__main__":
    main()
