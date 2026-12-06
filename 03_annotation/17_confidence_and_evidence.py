"""Do the confidence level and the evidence of a proposal tell the expert where to look?

Each model answer carries a confidence level (high / medium / low), a rationale and, for
LLMs, verbatim quotes checked against the paper text. The expert reviewed proposals with
these signals: high-confidence proposals with verified quotes were checked quickly,
medium / low-confidence ones, or ones without a verified quote, were investigated in the
paper. This script profiles the answers of each model (text source, confidence, quotes
found) and gives the share of proposals the expert corrected or rejected per confidence
level and per evidence status.

Inputs: data/model_proposals.jsonl (metadata of every model answer of the review),
        data/expert_decisions.jsonl.
Outputs: model_answer_profile.csv, correction_by_confidence.csv, tab_model_profile.tex,
         tab_correction_by_confidence.tex
"""

from __future__ import annotations

import importlib
from collections import Counter, defaultdict

from common import fmt, read_jsonl, tex_escape, write_csv, write_tex_table

rev = importlib.import_module("03_expert_review_of_proposals")
LEVELS = ["high", "medium", "low"]


def family(model: str) -> str:
    if "haiku" in model:
        return "Claude Haiku 5.5"
    return rev.family([model])


def main() -> None:
    answers = [a for a in read_jsonl("model_proposals.jsonl") if a.get("model")]
    # 1. profile of the answers of each model
    prof = defaultdict(Counter)
    for a in answers:
        c = prof[family(a["model"])]
        c["answers"] += 1
        c["fulltext"] += a["text_source"].startswith("pdf")
        c["abstract"] += a["text_source"] == "abstract"
        c[a["confidence"] or "none"] += 1
        c["rationale"] += a["has_rationale"]
        c["quotes"] += a["quotes"]
        c["found"] += a["quotes_found"]
    rows, tex = [], []
    for f, c in sorted(prof.items(), key=lambda kv: -kv[1]["answers"]):
        n = c["answers"]
        r = {"model": f, "answers": n, "fulltext": round(c["fulltext"] / n, 3),
             **{lv: round(c[lv] / n, 3) for lv in LEVELS}, "quotes": c["quotes"],
             "quotes_found": round(c["found"] / c["quotes"], 3) if c["quotes"] else None}
        rows.append(r)
        tex.append([tex_escape(f), f"{n:,}", f"{100 * r['fulltext']:.0f}\\%",
                    " / ".join(f"{100 * r[lv]:.0f}" for lv in LEVELS), f"{c['quotes']:,}",
                    f"{100 * r['quotes_found']:.1f}\\%" if r["quotes_found"] is not None else "--"])
    write_csv("model_answer_profile.csv", rows)
    write_tex_table("tab_model_profile.tex",
                    ["Model", "Answers", "Full text", "Confidence H / M / L (\\%)", "Quotes", "Quotes found"],
                    tex,
                    r"Answers of the annotation models. Full text: share of answers made on the PDF text "
                    r"(otherwise title and abstract). Quotes found: share of evidence quotes located in "
                    r"the paper text (fuzzy match, score $\geq 90$). GLiNER2 quotes are the passages it "
                    r"classified, not text it wrote.",
                    "tab:model_profile")

    # 2. expert outcome by confidence and evidence, for proposals of a single model family
    idx = defaultdict(list)
    for a in answers:
        idx[(a["paper_key"], a["dimension"])].append(a)
    groups = defaultdict(Counter)
    for d in read_jsonl("expert_decisions.jsonl"):
        fams = {rev.family([m]) for m in d["models"]}
        if len(fams) != 1:
            continue
        fam = fams.pop()
        cands = [a for a in idx[(d["paper_key"], d["dimension"])]
                 if a["model"] in d["models"] and a.get("addressed")]
        if not cands:
            continue
        a = cands[-1]
        changed = d["outcome"] != "accepted"
        ev = ("no quote" if not a["quotes"] else
              "all quotes found" if a["quotes_found"] == a["quotes"] else "quote not found")
        for key in ((fam, "confidence", a["confidence"]), (fam, "evidence", ev),
                    ("All", "confidence", a["confidence"]), ("All", "evidence", ev)):
            groups[key]["n"] += 1
            groups[key]["changed"] += changed
    rows, tex = [], []
    for (fam, kind, lv), c in sorted(groups.items()):
        rows.append({"model": fam, "signal": kind, "level": lv, "proposals": c["n"],
                     "changed": c["changed"], "change_rate": round(c["changed"] / c["n"], 3)})
    write_csv("correction_by_confidence.csv", rows)
    fams = [f for f in ("DeepSeek V4.1 Flash", "Claude Opus 5.5", "GLiNER2", "All")
            if any(r["model"] == f for r in rows)]
    def cell(f, kind, lv):
        r = next((r for r in rows if r["model"] == f and r["signal"] == kind and r["level"] == lv), None)
        return f"{100 * r['change_rate']:.1f}\\% ({r['proposals']:,})" if r and r["proposals"] >= 20 else "--"
    for kind, levels in (("confidence", LEVELS), ("evidence", ["all quotes found", "quote not found", "no quote"])):
        for lv in levels:
            tex.append([f"{kind.capitalize()}: {lv}"] + [cell(f, kind, lv) for f in fams])
        tex.append("midrule")
    tex.pop()
    write_tex_table("tab_correction_by_confidence.tex", ["Signal"] + [tex_escape(f) for f in fams], tex,
                    r"Share of proposals that the expert corrected or rejected, by the confidence stated "
                    r"by the model and by the status of its evidence quotes (number of proposals in "
                    r"brackets; proposals of a single model family, cells with fewer than 20 proposals "
                    r"not shown).",
                    "tab:correction_by_confidence", size=r"\scriptsize")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
