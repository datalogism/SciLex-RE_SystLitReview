"""Consolidate the result records extracted by SciLEx into comparable scores (Sections 6-7).

    python 01_consolidate_results.py

Input: data/result_records.jsonl (one row per cell of a results table of a paper of the corpus).
Rules (conservative, documented in the article):
  * only records kept by the reviewer and reporting the paper's OWN system (proposed = true);
  * benchmark: the (dataset, version) strings mapped to canonical benchmark names, versions kept
    apart (TACRED / TACREV / Re-TACRED; DocRED / Re-DocRED; NYT10 / NYT24 / NYT29 / unversioned NYT);
    unmapped strings are left out;
  * split: development / validation scores are left out;
  * metric class: F1 (micro / relation F1), IgnF1 (DocRED family), Accuracy; entity-only, NER,
    trigger, argument and evidence scores are left out; macro-F1 kept apart (MacroF1);
  * setting: 'zero-shot' or 'few-shot' when the setting / split mentions it (zero, few, K-shot,
    N-way...), else 'supervised';
  * values in [0, 1] are rescaled to [0, 100]; values outside [0, 100] are left out;
  * per (paper, benchmark, metric class, setting): the best value of the proposed system(s).
Output: outputs/scores.csv and outputs/scores_summary.json.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from codes import load_papers

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)

# canonical benchmark <- normalised 'dataset||version' or 'version' strings
CANON = {
    "TACRED": ["tacredtacred", "tacred"], "TACREV": ["tacrev", "tacredrevisit", "tacredtacrev", "tacredtacredrevisit"],
    "Re-TACRED": ["retacred", "tacredretacred"],
    "DocRED": ["docreddocred", "docred"], "DocRED (joint)": ["docredendtoendsplit"],
    "Re-DocRED": ["redocred", "redocredredocred", "redocredredocred2"],
    "NYT (unversioned)": ["nytnyt", "nyt"], "NYT24": ["nytnyt24", "nyt24"], "NYT29": ["nytnyt29", "nyt29"],
    "NYT* (partial match)": ["nytnyt"+"x"], "NYT10": ["nytnyt10", "nyt10nyt10", "nyt10", "nytnyt10d"],
    "NYT11": ["nyt11nyt11", "nyt11"], "NYT-FB": ["nytfbnytfb"],
    "WebNLG": ["webnlgwebnlg", "webnlg"], "SciERC": ["scierc", "scierc scierc"],
    "ACE2005": ["ace2005", "ace2005ace2005", "ace2005ace05"], "ACE2004": ["ace2004", "ace2004ace2004"],
    "CoNLL04": ["conll04", "conll04conll04"], "ADE": ["adeade", "ade"],
    "SemEval-2010 T8": ["semeval2010task8", "semeval2010task8semeval2010task8"],
    "FewRel": ["fewrelfewrel", "fewrel", "fewrel10"], "FewRel 2.0": ["fewrel20", "fewrelfewrel20", "fewrel20fewrel20"],
    "WikiZSL": ["wikizsl", "wikizslwikizsl"], "CDR": ["cdr", "cdrcdr"], "GDA": ["gda", "gdagda"],
    "ChemProt": ["chemprot", "chemprotchemprot"], "DDI": ["ddi", "ddiddi"], "BioRED": ["biored", "bioredbiored"],
    "DWIE": ["dwie", "dwiedwie"], "MATRES": ["matres", "matresmatres"], "HiEve": ["hieve", "hievehieve"],
    "REBEL": ["rebel", "rebelrebel"], "REDFM": ["redfm", "redfmredfm"], "HyperRED": ["hyperred", "hyperredhyperred"],
    "CrossRE": ["crossre", "crossrecrossre"], "DialogRE": ["dialogre", "dialogredialogre"],
    "KBP37": ["kbp37", "kbp37kbp37"], "Wiki80": ["wiki80", "wiki80wiki80"], "MNRE": ["mnre", "mnremnre"],
    "GENIA": ["genia", "geniagenia"], "TAC-KBP": ["tackbp2015", "tackbp2015tackbp2015"],
    "Wiki-NRE": ["wikinre", "wikinrewikinre"], "SemEval-2018 T7": ["semeval2018task7"],
}
LOOKUP = {}
for canon, keys in CANON.items():
    for key in keys:
        LOOKUP[key] = canon
EXCLUDE_METRIC = re.compile(r"ign|entity|ner\b|trigger|argument|evidence|head|tail|span|mention|men\b|coref|bleu|rouge|meteor|chrf|bert ?score|\bent\b", re.I)
SHOT = re.compile(r"zero|few|shot|k ?= ?\d|\d+ ?-?way|n-way|\bzs\b|\bfs\b|1-shot|5-shot", re.I)
DEV = re.compile(r"\bdev|valid", re.I)
REL = re.compile(r"\brel|triplet|triple f|strict|boundar|exact", re.I)
JOINT = {"ACE2005", "ACE2004", "CoNLL04", "SciERC", "ADE", "NYT (unversioned)", "NYT24", "NYT29", "WebNLG",
         "DocRED (joint)", "REBEL", "REDFM"}
# settings / metrics that report a subset, a sub-task or an ablation, not the main relation score
SUBSET = re.compile(r"entit|\bner\b|mention|event|trig|\barg|^p f1|\bintra|\binter|ablation|w/o|without|\bn ?= ?\d|\bepo\b|\bseo\b|"
                    r"normal|single|overlap|\d+ ?%|labell?ed data|partial|\be\d\b|^r$|^e$|layer|phase|\bcell\b|"
                    r"\btriples?\b|sentences? with|relation generation|entity generation|prior|\bmp\d|n=|=\s*\d", re.I)


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def canon(r: dict) -> str | None:
    d, v = norm(r["dataset"]), norm(r["version"])
    if r["version"].strip().endswith("*") and d == "nyt":
        return "NYT* (partial match)"
    for key in (d + v, v, d):
        if key in LOOKUP:
            return LOOKUP[key]
    return None


def metric_class(m: str) -> str | None:
    ml = m.lower()
    if "ign" in ml and "f1" in ml.replace(" ", "").replace("-", ""):
        return "IgnF1"
    if EXCLUDE_METRIC.search(m):
        return None
    if re.search(r"macro", ml) and re.search(r"f-?1|f ?score", ml):
        return "MacroF1"
    if re.search(r"f-?1|f ?score|f-measure|^f$", ml):
        return "F1"
    if re.search(r"acc", ml):
        return "Accuracy"
    return None


def main() -> None:
    papers = {p["key"]: p for p in load_papers()}
    recs = [json.loads(l) for l in (HERE / "data" / "result_records.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    stats = Counter(total=len(recs))
    best = {}
    for r in recs:
        if r.get("decision") not in ("kept", "undecided") or not r.get("proposed"):
            stats["not own system / rejected"] += 1
            continue
        b = canon(r)
        if not b:
            stats["unmapped benchmark"] += 1
            continue
        if DEV.search(r.get("split", "") + " " + r.get("setting", "")):
            stats["dev split"] += 1
            continue
        mc = metric_class(r.get("metric", ""))
        if not mc:
            stats["other metric"] += 1
            continue
        if SUBSET.search(r.get("setting", "")) or SUBSET.search(r.get("metric", "")) or SUBSET.search(r.get("split", "")):
            stats["subset / sub-task / ablation"] += 1
            continue
        try:
            v = float(r["value"])
        except (TypeError, ValueError):
            stats["no value"] += 1
            continue
        if 0 < v <= 1:
            v *= 100
        if not 0 < v <= 100:
            stats["out of range"] += 1
            continue
        setting = "few/zero-shot" if SHOT.search(r.get("setting", "") + " " + r.get("split", "")) or b in ("FewRel", "FewRel 2.0", "WikiZSL") and mc == "Accuracy" else "supervised"
        key = (r["paper_key"], b, mc, setting)
        stats["kept"] += 1
        rel = bool(REL.search(r.get("metric", "") + " " + r.get("setting", "")))
        cand = {"paper_key": r["paper_key"], "benchmark": b, "metric": mc, "setting": setting,
                "value": round(v, 2), "system": r["system"], "raw_metric": r["metric"],
                "raw_setting": r.get("setting", ""), "source": r["source"], "relation_level": rel}
        old = best.get(key)
        # an explicitly relation-level score always beats an unlabelled one; then the best value
        if old is None or (rel, v) > (old["relation_level"], old["value"]):
            best[key] = cand
    # duplicate Zotero copies of one paper (same DOI/title): keep one
    seen, uniq = set(), {}
    for key, row in best.items():
        p = papers.get(row["paper_key"], {})
        ident = (p.get("doi") or p.get("title", "").lower(), row["benchmark"], row["metric"], row["setting"])
        if ident not in seen:
            seen.add(ident)
            uniq[key] = row
    best = uniq
    # on joint (end-to-end) benchmarks, an unlabelled 'F1' may be an entity score: review it
    import statistics
    groups = defaultdict(list)
    for row in best.values():
        groups[(row["benchmark"], row["metric"], row["setting"])].append(row["value"])
    for row in best.values():
        vals = sorted(groups[(row["benchmark"], row["metric"], row["setting"])])
        row["flag"] = ""
        if row["benchmark"] in JOINT and row["metric"] == "F1" and not row["relation_level"] and not row["flag"]:
            row["flag"] = "unlabelled F1 on a joint benchmark"
    rows = []
    for row in best.values():
        p = papers.get(row["paper_key"], {})
        row.update({"label": p.get("label", ""), "year": p.get("year", ""), "types": "+".join(p.get("types", [])),
                    "backbone": "|".join(p.get("BACKBONE_FAMILY", [])), "eval_setting": "|".join(p.get("EVAL_SETTING", []))})
        rows.append(row)
    rows.sort(key=lambda r: (r["benchmark"], r["metric"], r["setting"], -r["value"]))
    cols = ["benchmark", "metric", "setting", "value", "flag", "relation_level", "label", "year", "types", "backbone", "eval_setting",
            "system", "raw_metric", "raw_setting", "source", "paper_key"]
    with (OUT / "scores.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    per = defaultdict(set)
    for r in rows:
        per[(r["benchmark"], r["metric"], r["setting"])].add(r["paper_key"])
    summary = {"records": dict(stats), "scores": len(rows), "papers_with_scores": len({r["paper_key"] for r in rows}),
               "benchmarks": {f"{b} | {m} | {s}": len(v) for (b, m, s), v in sorted(per.items(), key=lambda x: -len(x[1]))}}
    (OUT / "scores_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "benchmarks"}, indent=1))
    for k, v in list(summary["benchmarks"].items())[:40]:
        print(f"  {v:3d}  {k}")


if __name__ == "__main__":
    main()
