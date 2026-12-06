"""Freeze the second round of expert decisions (SciLEx review Survey2026, campaigns C1-C3, 23-24 Nov 2026).

    <SciLEx venv>/python 00b_freeze_round2.py [--review C:/Users/<you>/SciLEx/Survey2026]

The first round (data/expert_decisions.jsonl, 7,125 decisions) comes from the review SurveyRE_ScilexV4. The second
round was run in the consolidated review Survey2026 with a local Claude Opus 5.5 agent (campaigns.yml). It is kept
apart (decision of 2026-12-02): data/expert_decisions_round2.jsonl, one line per decision, with
- models: the campaign's model (campaigns.yml), since the decisions do not record it;
- paper_type: the contribution type of the paper in the corpus (../00_corpus/papers.csv, matched by DOI); for a
  paper of several types, the first type (models, datasets, benchmarks, surveys) the dimension applies to;
- campaign: "<paper_type>-round2-<C>", so that common.type_of_campaign gives the type.
The file is added to data/MANIFEST.json. Readers do not need to run this script.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from common import DATA, TYPE_OF_LABEL, applies_to, grid, live_corpus

ORDER = ["models", "datasets", "benchmarks", "surveys"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", type=Path, default=Path.home() / "SciLEx" / "Survey2026")
    a = ap.parse_args()
    camps = {c["id"]: c for c in yaml.safe_load((a.review / "campaigns.yml").read_text(encoding="utf-8"))["campaigns"]}
    from scilex.gui.services.screening import paper_key  # SciLEx's key: doi:<DOI>, else title:<title>|<year>
    types = {}
    for r in live_corpus():
        ts = [TYPE_OF_LABEL[c.split(" / ", 1)[1]] for c in r["zotero_collections"].split(";") if c]
        key = paper_key(r)
        title_key = paper_key({"title": r["title"], "date": r["date"]})
        for k in (key, title_key, title_key.split("|")[0]):  # a decision may predate the DOI of its paper
            types.setdefault(k.lower(), ts)
    g = grid()
    src = a.review / "output" / a.review.name / "annotations" / "llm" / "decisions.jsonl"
    out, untyped = [], 0
    for line in src.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        k = d["paper_key"].lower()
        ts = types.get(k) or types.get(k.split("|")[0], [])
        app = applies_to(g[d["dimension"]]) if d["dimension"] in g else set()
        cand = [t for t in ORDER if t in ts and (t in app or (t == "benchmarks" and app & {"datasets", "models"}))]
        ptype = (cand or [t for t in ORDER if t in ts] or ["other"])[0]
        untyped += ptype == "other"
        d["models"] = d.get("models") or list(camps.get(d["campaign"], {}).get("llm_models", []))
        d["paper_type"] = ptype
        d["campaign"] = f"{ptype}-round2-{d['campaign']}"
        out.append(d)
    path = DATA / "expert_decisions_round2.jsonl"
    path.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in out), encoding="utf-8")
    man = json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))
    man["files"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    man.setdefault("sources", {})["round2"] = {"review": a.review.name, "decisions": len(out),
                                               "frozen_from": str(src.relative_to(a.review))}
    (DATA / "MANIFEST.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(f"{len(out)} decisions written ({untyped} on papers not in the corpus)")


if __name__ == "__main__":
    main()
