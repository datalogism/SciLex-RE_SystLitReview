"""Drivers read from the SciLEx tags of the model papers: reporting quality and distance to the frontier.

    python -I 10_tag_drivers.py      # after 04_from_records.py; standard library only

Tags: data/results_papers_tags.csv (snapshot of the Survey2026 tags of the 204 papers, 2026-11-19); values are
normalised (case, NSP/NA/? = not coded).

(3) Reporting quality vs extraction errors. Unit: the 220 extracted scores checked by hand against the papers
    (141 best scores of the configurations, data/topk_verification.csv; 79 decoder/LLM scores,
    data/llm_verification_checks.csv). Outcome: the extracted score needed a correction (corrected, moved to
    another configuration, or removed). Factors: tags of the paper the score was read in (VERSION_UNSTATED,
    MATCH_CRITERION stated, NOREL_EXCLUDED stated), whether the score is the paper's own model or a baseline,
    and whether the table came from LaTeX or from the PDF.
(2) Distance to the frontier. Unit: proposed systems (own-paper results, checked or kept by 04) of the
    configurations of Table 13. Gap at publication = score - best score of the configuration published up
    to the same year (including the system itself): 0 = the system set or matched the state of the art.
    Factors: tags of the system's paper (BACKBONE_FAMILY, PTM, TRAINING_REGIME, EVAL_SETTING, LLM_ROLE, INPUT,
    ARCHI_COMPONENT graph layers). Descriptive: counts, median gap, share setting the state of the art.
Outputs: outputs/tag_reporting_errors.csv, outputs/tag_frontier.csv, outputs/tag_drivers_summary.txt
"""

from __future__ import annotations

import csv
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT, DATA = HERE / "outputs", HERE / "data"
MISSING = {"", "?", "nsp", "na", "n/a", "nan", "none_coded"}
TABLE_CONFIGS = {"NYT24-exact", "NYT24-partial", "NYT29", "NYT11-HRL", "WebNLG-exact", "WebNLG-partial", "TACRED", "SemEval2010T8",
                 "DocRED", "DocRED-DS", "Re-DocRED", "FewRel-5w1s", "FewRel-5w5s", "FewRel-10w1s", "FewRel-10w5s", "ACE2005",
                 "SciERC", "CoNLL04", "ADE", "CDR", "GDA", "ChemProt", "DDI"}


def load_tags() -> dict:
    tags = {}
    for r in csv.DictReader((DATA / "results_papers_tags.csv").open(encoding="utf-8")):
        d = defaultdict(set)
        for t in re.split(r"[;|]", r["tags"]):
            if ":" in t:
                k, v = t.split(":", 1)
                v = v.strip()
                if v.lower() not in MISSING:
                    d[k.strip()].add(v.lower())
        tags[r["paper_key"]] = d
    return tags


def one(d, key, mapping=None, default="not coded"):
    vals = d.get(key, set())
    if not vals:
        return default
    if mapping:
        return mapping(vals)
    return "|".join(sorted(vals))


def table(rows, factor, outcome, label):
    groups = defaultdict(list)
    for r in rows:
        groups[r[factor]].append(r[outcome])
    lines = [f"{label} by {factor}:"]
    for g, vs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"  {g:28} n={len(vs):3}  {sum(vs) / len(vs) * 100:5.1f}%")
    return lines


def main() -> None:
    tags = load_tags()
    R = [json.loads(l) for l in (DATA / "results_records.jsonl").open(encoding="utf-8")]
    src_of = defaultdict(set)  # (paper, system, value) -> latex/pdf
    for r in R:
        if isinstance(r["value"], (int, float)):
            v = r["value"] * 100 if 0 < r["value"] <= 1 else r["value"]
            src_of[(r["paper_key"], r["system"], round(v, 2))].add(r["source"])

    # ---------------------------------------------------------------- (3) reporting quality vs errors
    checks = []
    sheet = {(r["config"], r["system"], round(float(r["score"]), 2)): r for r in csv.DictReader((OUT / "topk_to_verify.csv").open(encoding="utf-8"))}
    for v in csv.DictReader((DATA / "topk_verification.csv").open(encoding="utf-8")):
        s = sheet.get((v["config"], v["system"], round(float(v["extracted_score"]), 2)))
        if s:
            checks.append(dict(config=v["config"], system=v["system"], paper=s["paper_key"], own=s["status"].startswith("own"),
                               error=v["verdict"] != "ok", verdict=v["verdict"], score=float(v["extracted_score"]), kind="top scores"))
    llm_sheet = list(csv.DictReader((OUT / "llm_to_verify.csv").open(encoding="utf-8")))
    llm_checks = list(csv.DictReader((DATA / "llm_verification_checks.csv").open(encoding="utf-8")))
    for s, v in zip(llm_sheet, llm_checks):  # same order (79 rows)
        assert s["config"] == v["config"]
        checks.append(dict(config=v["config"], system=s["system"], paper=s["paper_key"], own=None,
                           error=v["verdict"] != "ok", verdict=v["verdict"], score=float(s["score"]), kind="LLM scores"))
    for c in checks:
        d = tags.get(c["paper"], {})
        c["version_stated"] = one(d, "VERSION_UNSTATED", lambda v: "stated" if "0" in v else "unstated")
        c["match_criterion"] = one(d, "MATCH_CRITERION", lambda v: "stated (" + "|".join(sorted(v)) + ")")
        c["norel_rule"] = one(d, "NOREL_EXCLUDED", lambda v: "stated")
        c["role"] = "own model" if c["own"] else ("baseline" if c["own"] is False else "LLM row")
        srcs = src_of.get((c["paper"], c["system"], round(c["score"], 2)), set())
        c["table_source"] = "|".join(sorted(srcs)) or "unknown"
    with (OUT / "tag_reporting_errors.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(checks[0]))
        w.writeheader()
        w.writerows(checks)
    L = [f"(3) Extracted scores checked against the papers: {len(checks)}; needing a correction: "
         f"{sum(c['error'] for c in checks)} ({sum(c['error'] for c in checks) / len(checks) * 100:.0f}%).", ""]
    for kind in ("top scores", "LLM scores"):
        sub = [c for c in checks if c["kind"] == kind]
        L.append(f"-- {kind} (n={len(sub)}, errors {sum(c['error'] for c in sub)})")
        for fac in ("role", "table_source", "version_stated", "match_criterion", "norel_rule"):
            L += table(sub, fac, "error", "  share needing correction")
        L.append("")

    # ---------------------------------------------------------------- (2) distance to the frontier
    rec = [r for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8"))
           if r["config"] in TABLE_CONFIGS and "unverified" not in r["status"]]
    by = defaultdict(list)
    for r in rec:
        by[r["config"]].append((int(r["year"]), float(r["score"])))
    sysrows = []
    for r in rec:
        if not r["status"].startswith("own"):
            continue
        y, s = int(r["year"]), float(r["score"])
        front = max(sc for yy, sc in by[r["config"]] if yy <= y)
        d = tags.get(r["source"], {})
        bb = d.get("BACKBONE_FAMILY", set())
        backbone = ("decoder-only" if "decoderonly" in bb else "encoder-decoder" if "encoderdecoder" in bb
                    else "encoder-only" if "encoderonly" in bb else "non-Transformer" if "nontransformer" in bb else "not coded")
        reg = d.get("TRAINING_REGIME", set())
        regime = ("instruction tuning" if "instructiontuning" in reg else "PEFT" if "peft" in reg else
                  "continued pre-training" if "continuedpretraining" in reg else "fine-tuning" if "finetuning" in reg
                  else "no training" if "notraining" in reg else "other" if reg else "not coded")
        ptm = d.get("PTM", set())
        ptm_fam = ("domain BERT (Sci/Bio/PubMed)" if ptm & {"scibert", "biobert", "pubmedbert", "bluebert"} else
                   "RoBERTa/DeBERTa" if ptm & {"roberta", "deberta", "debertav3"} else
                   "T5/BART" if ptm & {"t5", "bart", "flan-t5", "flant5"} else "BERT/SpanBERT/ALBERT" if ptm & {"bert", "spanbert", "albert", "luke"}
                   else "word vectors only (GloVe, word2vec)" if ptm & {"glove", "word2vec"} else "other" if ptm else "not coded")
        role = d.get("LLM_ROLE", set())
        sysrows.append(dict(config=r["config"], system=r["model"], year=y, score=s, gap=round(s - front, 2), sota=s >= front - 1e-9,
                            backbone=backbone, regime=regime, ptm=ptm_fam,
                            eval_setting="|".join(sorted(d.get("EVAL_SETTING", set()))) or "not coded",
                            llm_role=("LLM extractor" if "extractor" in role else "LLM data generator" if "datagenerator" in role
                                      else "no LLM" if "none" in role else "not coded"),
                            gold_entities="gold entities" if "goldentities" in d.get("INPUT", set()) else "text only",
                            graph_layers="graph layers" if d.get("ARCHI_COMPONENT", set()) & {"gcn", "gat", "graph"} else "no graph layers"))
    with (OUT / "tag_frontier.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(sysrows[0]))
        w.writeheader()
        w.writerows(sysrows)
    L.append(f"(2) Proposed systems of the Table 13 configurations: {len(sysrows)} results ({len({r['system'] for r in sysrows})} systems). "
             "Gap = score - state of the art at publication (points); SOTA = set or matched it.")
    for fac in ("backbone", "ptm", "regime", "eval_setting", "llm_role", "gold_entities", "graph_layers"):
        groups = defaultdict(list)
        for r in sysrows:
            groups[r[fac]].append(r)
        L.append(f"  by {fac}:")
        for g, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            L.append(f"    {g:34} n={len(rs):3}  median gap = {statistics.median(x['gap'] for x in rs):6.2f}  "
                     f"SOTA {sum(x['sota'] for x in rs):2}/{len(rs):<3}  mean year {statistics.mean(x['year'] for x in rs):.0f}")
    (OUT / "tag_drivers_summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
