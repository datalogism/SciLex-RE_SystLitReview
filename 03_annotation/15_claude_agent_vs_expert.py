"""Agreement between Claude Opus 5.5 run as an annotation agent and the domain expert.

Sample: 12 papers already coded and validated by the expert (3 per contribution type:
models, datasets, surveys, benchmarks), 440 (paper, dimension) cells. Claude received the
paper text, the V7 grid and guideline and the list of dimensions to code -- never the
expert's codes -- and its answers were replayed through SciLex-LmmAnnotator (schema,
closed vocabularies, verbatim check of the evidence quotes) before scoring.

Input: data/claude_agent_sample.csv (type, key, tag, human, model, confidence, ...).
Most expert codes of the sample started from a proposal of another model (DeepSeek V4.1
Flash and/or GLiNER2, data/expert_decisions.jsonl, matched by DOI through
data/claude_agent_sample_papers.csv): agreement is reported by origin of the expert code.

Outputs (./outputs): claude_agent_vs_expert.csv, tab_claude_agent_vs_expert.tex
"""

from __future__ import annotations

import csv
from collections import defaultdict

from agreement import norm
from common import DATA, fmt, read_jsonl, write_csv, write_tex_table

import importlib
summary = importlib.import_module("02_model_vs_expert").summary

FREE_TEXT = {"KEY_FINDINGS"}  # free text: not comparable by value sets
SPECIAL = {"nsp", "na"}


def doi_to_key() -> dict[str, str]:
    """SciLEx decisions identify papers by DOI; the sample by Zotero key."""
    with (DATA / "claude_agent_sample_papers.csv").open(encoding="utf-8") as f:
        return {"doi:" + r["doi"]: r["key"] for r in csv.DictReader(f)}


def main() -> None:
    with (DATA / "claude_agent_sample.csv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["tag"] not in FREE_TEXT]
    d2k = doi_to_key()
    proposed, first_values = {}, {}
    for d in read_jsonl("expert_decisions.jsonl"):
        k = d["paper_key"]
        k = d2k.get(k.lower(), k)
        proposed[(k, d["dimension"])] = d["outcome"]
        first_values[(k, d["dimension"])] = norm(d.get("proposed") or [])
    cells = [(r["key"], r["tag"], norm(r["human"].split("|")), norm(r["model"].split("|")),
              r["type"], r["confidence"]) for r in rows]
    out, tex = [], []

    def add(name, sub, tex_row=True):
        s = summary([c[:4] for c in sub])
        if not s:
            return
        out.append({"subset": name, **{k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}})
        if tex_row:
            ci = f" [{fmt(s['alpha_lo'])}, {fmt(s['alpha_hi'])}]" if s["papers"] >= 20 else ""
            tex.append([name, s["papers"], s["cells"], fmt(s["exact"]), fmt(s["f1"]), fmt(s["alpha"]) + ci])

    origin = {(c[0], c[1]): proposed.get((c[0], c[1]), "none") for c in cells}
    print(f"{len(cells)} cells; origin of the expert code:",
          {o: sum(v == o for v in origin.values()) for o in set(origin.values())})
    # on corrected cells: does Claude side with the expert's correction or with the rejected proposal?
    corr = [c for c in cells if origin[(c[0], c[1])] == "corrected"]
    with_expert = sum(c[3] == c[2] for c in corr)
    with_proposal = sum(c[3] == first_values[(c[0], c[1])] for c in corr)
    print(f"corrected cells: {len(corr)}; Claude = expert's correction: {with_expert}; "
          f"Claude = rejected proposal: {with_proposal}")
    add("All cells", cells)
    tex.append("midrule")
    for o, lab in (("none", "Coded from scratch"), ("accepted", "From an accepted proposal"),
                   ("corrected", "From a corrected proposal")):
        add(lab, [c for c in cells if origin[(c[0], c[1])] == o])
    tex.append("midrule")
    for t, lab in (("models", "Model papers"), ("datasets", "Dataset papers"),
                   ("surveys", "Surveys"), ("benchmark", "Benchmark papers")):
        add(lab, [c for c in cells if c[4] == t])
    tex.append("midrule")
    for conf in ("high", "medium", "low"):
        add(f"Confidence {conf}", [c for c in cells if c[5] == conf])
    # special values: the model says "not stated / not applicable", the expert gives a value, or vice versa
    m_special = sum(1 for c in cells if c[3] <= SPECIAL and c[3] and not (c[2] <= SPECIAL))
    h_special = sum(1 for c in cells if c[2] <= SPECIAL and c[2] and not (c[3] <= SPECIAL))
    print(f"model NSP/NA vs expert value: {m_special}; expert NSP/NA vs model value: {h_special}")
    by_tag = defaultdict(list)
    for c in cells:
        by_tag[c[1]].append(c[:4])
    for tag, sub in sorted(by_tag.items()):
        s = summary(sub)
        out.append({"subset": f"dim:{tag}", **{k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}})
    out.append({"subset": "corrected proposals: Claude = expert's correction", "cells": with_expert})
    out.append({"subset": "corrected proposals: Claude = rejected proposal", "cells": with_proposal})
    write_csv("claude_agent_vs_expert.csv", out)
    write_tex_table("tab_claude_agent_vs_expert.tex",
                    ["Subset", "Papers", "Cells", "Exact", "F1", r"$\alpha$"], tex,
                    r"Agreement of Claude Opus 5.5, run as an annotation agent without the expert's codes, "
                    r"with the expert on 12 validated papers (3 per contribution type; free-text "
                    r"\textit{KeyFindings} excluded). Same measures as Table~\ref{tab:model_vs_expert}; "
                    r"confidence is the one stated by the model. Origin: whether the expert coded the cell from scratch or decided a DeepSeek/GLiNER2 proposal; 12 papers are too few for a bootstrap CI.",
                    "tab:claude_agent_vs_expert")
    for r in out:
        if not r["subset"].startswith("dim:"):
            print(r)


if __name__ == "__main__":
    main()
