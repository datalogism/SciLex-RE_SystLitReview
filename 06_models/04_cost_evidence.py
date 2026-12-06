"""Collect, per model paper, the evidence quotes about computational cost (Section 6.7).

    python 04_cost_evidence.py

Source: the answers of the annotation models to the V7 dimension COST_REPORT in the SciLEx review
SurveyRE_ScilexV4 (annotations/llm/*.jsonl): each answer cites the passages of the paper that report
hardware, training time, parameters, steps or inference time. Quotes are matched to the papers of the
snapshot by DOI / Zotero key, de-duplicated, and written to outputs/cost_evidence.json, with the
quantities found in them (GPU type and count, hours, parameters, steps, epochs) parsed by regex.
These parsed values are a starting point: the inputs of the cost table are checked by hand.
"""

from __future__ import annotations

import glob
import json
import re
from collections import defaultdict
from pathlib import Path

from codes import load_papers

HERE = Path(__file__).resolve().parent
LLM = Path.home() / "SciLEx" / "SurveyRE_ScilexV4" / "output" / "SurveyRE_ScilexV4" / "annotations" / "llm"
OUT = HERE / "outputs"

GPU = re.compile(r"(\d+|one|two|four|eight|single|sixteen|32|64)?\s*(?:x\s*)?(NVIDIA\s+)?(Tesla\s+)?"
                 r"(A100|V100|H100|A6000|RTX\s?A6000|A40|A10G?|P100|T4|K80|TITAN\s?(?:RTX|Xp?|V)|GTX\s?1080\s?Ti|"
                 r"RTX\s?(?:2080|3090|4090|3080|8000)\s?(?:Ti)?|TPU\s?v\d)", re.I)
HOURS = re.compile(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|h\b|days?|minutes?|mins?)", re.I)
PARAMS = re.compile(r"(\d+(?:\.\d+)?)\s*(B|M|billion|million)\s*(?:parameters|params)?", re.I)
STEPS = re.compile(r"(\d[\d,.]*\s*[kK]?)\s*(?:training\s+)?(steps|iterations|updates)", re.I)
EPOCHS = re.compile(r"(\d+)\s*epochs?", re.I)
WORDS = {"one": 1, "single": 1, "two": 2, "four": 4, "eight": 8, "sixteen": 16}


def main() -> None:
    papers = {p["key"]: p for p in load_papers() if "models" in p["types"]}
    by_doi = {p["doi"].replace("https://doi.org/", ""): k for k, p in papers.items() if p["doi"]}
    ev = defaultdict(lambda: {"quotes": [], "values": set()})
    for f in sorted(glob.glob(str(LLM / "*.jsonl"))):
        if Path(f).name in ("decisions.jsonl", "pilots.jsonl", "pilot_answers.jsonl"):
            continue
        for line in open(f, encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("dimension") != "COST_REPORT" or not r.get("addressed"):
                continue
            key = r.get("zotero_key") if r.get("zotero_key") in papers else None
            if not key:
                pk = str(r.get("paper_key", "")).lower()
                key = by_doi.get(pk.replace("doi:", "")) if pk.startswith("doi:") else None
            if not key:
                continue
            for v in r.get("values", []):
                ev[key]["values"].add(v)
            for q in r.get("evidence", []):
                text = q.get("quote", "").strip()
                if text and q.get("found", True) and text not in ev[key]["quotes"]:
                    ev[key]["quotes"].append(text)
    out = {}
    for key, e in ev.items():
        txt = " | ".join(e["quotes"])
        gpus = []
        for m in GPU.finditer(txt):
            n = m.group(1)
            n = WORDS.get(n.lower(), n) if n else None
            gpus.append({"n": int(n) if str(n).isdigit() else None, "type": re.sub(r"\s+", " ", m.group(4)).upper()})
        p = papers[key]
        out[key] = {"label": p["label"], "year": p["year"], "ptm": p.get("PTM", []),
                    "backbone": p.get("BACKBONE_FAMILY", []), "regime": p.get("TRAINING_REGIME", []),
                    "cost_report": p.get("COST_REPORT", []), "llm_values": sorted(e["values"]),
                    "gpus": gpus, "hours": HOURS.findall(txt), "params": PARAMS.findall(txt),
                    "steps": STEPS.findall(txt), "epochs": EPOCHS.findall(txt), "quotes": e["quotes"]}
    (OUT / "cost_evidence.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    full = [k for k, v in out.items() if v["gpus"] and v["hours"]]
    print(f"model papers with cost evidence: {len(out)}; with hardware: {sum(1 for v in out.values() if v['gpus'])}; "
          f"with hardware + time: {len(full)}")
    for k in sorted(full, key=lambda k: (out[k]["year"] or 0)):
        v = out[k]
        print(f"{v['year']} {v['label'][:22]:22s} gpus={[(g['n'], g['type']) for g in v['gpus']][:3]} "
              f"hours={v['hours'][:4]} params={v['params'][:3]} ptm={v['ptm'][:3]}")


if __name__ == "__main__":
    main()
