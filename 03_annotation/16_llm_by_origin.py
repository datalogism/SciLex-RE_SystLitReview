"""LLM-assisted annotation of the new papers vs completion of the first-version papers.

Splits the expert's decisions on the model proposals (data/expert_decisions.jsonl) by
origin of the paper (outputs/paper_status_by_paper.csv, from 07_v1_vs_release.py):
  - first version: papers of the first review, whose V6 codes were migrated to V7 and whose
    remaining (mostly new) V7 dimensions were completed with proposals;
  - new: papers added by the revision, annotated from scratch with proposals;
  - outside the release: papers matched to neither (added after the release snapshot).
Per origin and model family: proposals, outcomes, mean change (MASI), share of the
proposals on dimensions that are new in V7, and share of the decisions recorded in bulk.

Outputs: llm_by_origin.csv, llm_joint_proposals.csv, tab_llm_by_origin.tex
"""

from __future__ import annotations

import csv
import importlib
import re
from collections import Counter, defaultdict

from common import DATA, OUT, decisions, fmt, grid, tex_escape, write_csv, write_tex_table

rev = importlib.import_module("03_expert_review_of_proposals")
ORIGINS = [("new", "New papers"), ("v1", "First-version papers"), ("outside", "Outside the release")]


def nkey(k: str) -> str:
    return re.sub(r"[^0-9a-z]", "", k.lower().replace("doi:", ""))


def main() -> None:
    with (OUT / "paper_status_by_paper.csv").open(encoding="utf-8") as f:
        status = {nkey(r["release_key"]): r["status"] for r in csv.DictReader(f)}
    new_dims = {t for t, r in grid().items() if r.get("Status vs V6", "").strip().lower() == "new"}
    ds = decisions()
    per_minute = Counter(d["at"][:16] for d in ds)
    for d in ds:
        s = status.get(nkey(d["paper_key"]), "")
        d["origin"] = "new" if s.startswith("new") else "v1" if s.startswith("kept") else "outside"
        d["family"] = rev.family(d["models"])
        d["bulk"] = per_minute[d["at"][:16]] > rev.BURST
    rows, tex = [], []
    for o, lab in ORIGINS:
        sub = [d for d in ds if d["origin"] == o]
        groups = defaultdict(list)
        for d in sub:
            groups[d["family"]].append(d)
        items = [("All", sub)] + sorted(groups.items(), key=lambda kv: -len(kv[1]))
        for fam, g in items:
            if len(g) < 20 and fam != "All":
                continue
            s = rev.stats(g)
            on_new = sum(d["dimension"] in new_dims for d in g) / len(g)
            bulk = sum(d["bulk"] for d in g) / len(g)
            rows.append({"origin": o, "model": fam, **{k: round(v, 3) if isinstance(v, float) else v
                                                        for k, v in s.items()},
                         "share_new_v7_dims": round(on_new, 3), "share_bulk": round(bulk, 3)})
            name = (r"\textit{" + lab + "}") if fam == "All" else r"\quad " + tex_escape(fam)
            tex.append([name, s["papers"], f"{s['decisions']:,}", f"{100 * s['accept_rate']:.1f}\\%",
                        f"{100 * s['correct_rate']:.1f}\\%", fmt(s["mean_masi_change"]),
                        f"{100 * on_new:.0f}\\%", f"{100 * bulk:.0f}\\%"])
        tex.append("midrule")
    tex.pop()
    write_csv("llm_by_origin.csv", rows)
    # joint proposals (values of DeepSeek and GLiNER2 merged): outcome of each model's own values
    joint = defaultdict(Counter)
    for d in ds:
        if d["family"] == "DeepSeek V4.1 Flash + GLiNER2":
            for m, o in (d.get("model_outcomes") or {}).items():
                joint[rev.family([m])][o] += 1
    write_csv("llm_joint_proposals.csv", [{"model": m, "answers": sum(c.values()), **c} for m, c in joint.items()])
    for m, c in joint.items():
        print(m, {k: round(v / sum(c.values()), 3) for k, v in c.items()})
    write_tex_table("tab_llm_by_origin.tex",
                    ["Papers / model", "Papers", "Proposals", "Accepted", "Corrected", "Change",
                     "New dims", "Bulk"], tex,
                    r"Expert review of the model proposals by origin of the paper: papers added by the "
                    r"revision (annotated from scratch) and papers of the first version (V6 codes migrated, "
                    r"remaining V7 dimensions completed). Change: mean MASI distance between proposal and "
                    r"final code. New dims: share of proposals on dimensions introduced by V7. Bulk: share "
                    r"of decisions recorded in bulk operations (more than " + str(rev.BURST) +
                    r" per minute). Model families with fewer than 20 proposals are counted in the totals only.",
                    "tab:llm_by_origin", size=r"\scriptsize")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
