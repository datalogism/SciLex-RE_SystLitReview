"""Draw a reproducible audit sample of the released annotations (reviewer request for a
post-hoc audit of single-expert annotations).

Stratified by paper type and dimension group; fixed seed. Writes outputs/audit_sample.csv
with empty columns for a second annotator (value, verdict: correct / partially / wrong,
comment). Once filled in, run with --score to get the audit accuracy and Krippendorff's
alpha (MASI) between the released code and the auditor's code.

    python 06_audit_sample.py [--size 150] [--seed 2026]
    python 06_audit_sample.py --score outputs/audit_sample_filled.csv
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter, defaultdict

from agreement import alpha, norm
from common import OUT, TYPE_OF_LABEL as TYPE_OF, grid, read_csv, write_csv


def draw(size: int, seed: int) -> None:
    g = grid()
    strata = defaultdict(list)
    for r in read_csv("release_tags.csv"):
        tags = [t for t in r["tags"].split(";") if ":" in t and "-AUTO:" not in t]
        ptype = next((TYPE_OF.get(t.split(":", 1)[1]) for t in tags if t.startswith("PAPER_TYPE:")), None)
        values = defaultdict(list)
        for t in tags:
            dim, v = t.split(":", 1)
            if dim in g and v != "?" and g[dim].get("Group") != "Screening":
                values[dim].append(v)
        for dim, vs in values.items():
            strata[(ptype, g[dim]["Group"])].append({"zotero_key": r["zotero_key"], "doi": r["doi"],
                                                    "title": r["title"], "paper_type": ptype,
                                                    "dimension": dim, "released_value": "|".join(sorted(vs))})
    rng = random.Random(seed)
    total = sum(len(v) for v in strata.values())
    sample = []
    for key in sorted(strata, key=str):
        items = strata[key]
        k = max(1, round(size * len(items) / total))
        sample += rng.sample(items, min(k, len(items)))
    for s in sample:
        s.update({"auditor_value": "", "verdict": "", "comment": ""})
    write_csv("audit_sample.csv", sample)
    print(f"{len(sample)} cells drawn from {total} coded cells; seed={seed}")
    print(Counter((s["paper_type"]) for s in sample))


def score(path: str) -> None:
    with open(path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("verdict")]
    c = Counter(r["verdict"].strip().lower() for r in rows)
    units = [[norm(r["released_value"].split("|")), norm(r["auditor_value"].split("|"))]
             for r in rows if r.get("auditor_value")]
    print(f"{len(rows)} audited cells: {dict(c)}; correct = {c['correct'] / len(rows):.3f}")
    print(f"alpha (MASI) released vs auditor: {alpha(units):.3f} on {len(units)} cells")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=150)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--score")
    a = ap.parse_args()
    score(a.score) if a.score else draw(a.size, a.seed)
