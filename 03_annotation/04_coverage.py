"""Completeness of the released annotations (release of 2026-11-18, 385 papers).

For each V7 dimension, among the papers of the types it applies to (grid columns
surveys/datasets/models; benchmark papers, a type of their own, are coded on every dimension
that applies to dataset or model papers): papers with a human
code, with an explicit 'not stated' code (NSP / 0 where meaningful), with only a model
proposal (DIM-AUTO), still marked '?' (to fill in), or without any tag.

Output: coverage.csv, tab_coverage.tex
"""

from __future__ import annotations

from collections import Counter

from common import (PAPER_TYPES, TYPE_OF_LABEL, applies_to, grid, live_corpus, read_csv, tex_escape, use_release,
                    write_csv, write_tex_table)
NOT_STATED = {"nsp", "na", "none"}


def main() -> None:
    g = grid()
    papers = []
    for r in (read_csv("release_tags.csv") if use_release() else live_corpus()):
        tags = [t for t in r["tags"].split(";") if ":" in t]
        ptypes = {TYPE_OF_LABEL.get(t.split(":", 1)[1]) for t in tags if t.startswith("PAPER_TYPE:")} - {None}
        papers.append((ptypes, tags))
    print("papers per type:", Counter(t for p, _ in papers for t in p), "untyped:", sum(1 for p, _ in papers if not p))

    rows = []
    for tag, row in g.items():
        if row.get("Group") == "Screening":
            continue
        applies = applies_to(row)
        scope = [tags for ptypes, tags in papers if ptypes & applies]
        c = Counter()
        for tags in scope:
            human = [t.split(":", 1)[1] for t in tags if t.startswith(tag + ":")]
            auto = [t for t in tags if t.startswith(tag + "-AUTO:")]
            values = [v for v in human if v != "?"]
            if values and all(v.casefold() in NOT_STATED for v in values):
                c["not_stated"] += 1
            elif values:
                c["coded"] += 1
            elif auto:
                c["proposal_only"] += 1
            elif "?" in human:
                c["to_fill"] += 1
            else:
                c["untagged"] += 1
        n = len(scope)
        if not n:
            continue
        rows.append({"dimension": tag, "group": row.get("Group", ""), "papers_in_scope": n,
                     **{k: c[k] for k in ("coded", "not_stated", "proposal_only", "to_fill", "untagged")},
                     "completeness": round((c["coded"] + c["not_stated"]) / n, 3)})
    write_csv("coverage.csv", rows)
    # completeness per contribution type (a paper of several types counts in each)
    per_type = []
    for t in PAPER_TYPES:
        c = Counter()
        typed = [tags for ptypes, tags in papers if t in ptypes]
        for tag, row in g.items():
            if row.get("Group") == "Screening" or t not in applies_to(row):
                continue
            for tags in typed:
                vals = [x.split(":", 1)[1] for x in tags if x.startswith(tag + ":") and not x.endswith(":?")]
                c["cells"] += 1
                c["coded"] += bool(vals)
        per_type.append({"paper_type": t, "papers": len(typed), "cells": c["cells"],
                         "completeness": round(c["coded"] / c["cells"], 3) if c["cells"] else ""})
    write_csv("coverage_by_type.csv", per_type)
    print("completeness by type:", per_type)
    by_group = {}
    for r in rows:
        gsum = by_group.setdefault(r["group"], Counter())
        gsum.update({k: r[k] for k in ("papers_in_scope", "coded", "not_stated", "proposal_only", "to_fill", "untagged")})
        gsum["dims"] += 1
    tex = []
    for grp, s in by_group.items():
        n = s["papers_in_scope"]
        tex.append([tex_escape(grp), s["dims"], f"{n:,}"] +
                   [f"{100 * s[k] / n:.0f}\\%" for k in ("coded", "not_stated", "proposal_only", "to_fill", "untagged")])
    total = Counter()
    for s in by_group.values():
        total.update(s)
    tex.append("midrule")
    tex.append(["All", total["dims"], f"{total['papers_in_scope']:,}"] +
               [f"{100 * total[k] / total['papers_in_scope']:.0f}\\%" for k in ("coded", "not_stated", "proposal_only", "to_fill", "untagged")])
    write_tex_table("tab_coverage.tex",
                    ["Group", "Dims", "Cells", "Coded", "Not stated", "Proposal only", "To fill", "Untagged"],
                    tex,
                    (r"Completeness of the released annotations (385 papers): " if use_release() else
                     f"Completeness of the annotations of the corpus ({len(papers)} papers): ") +
                    r"share of (paper, dimension) "
                    r"cells, restricted to the paper types each dimension applies to.",
                    "tab:coverage")
    print(f"overall completeness: {(total['coded'] + total['not_stated']) / total['papers_in_scope']:.3f}")


if __name__ == "__main__":
    main()
