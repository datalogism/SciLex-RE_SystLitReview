"""Expert codes vs. an independent reference: Linked Papers With Code (LPWC).

LPWC (https://linkedpaperswithcode.com) is the RDF version of PapersWithCode. Its links between a
paper and its tasks, methods, evaluation datasets and code repositories were made by the
PapersWithCode community and by automatic extraction, independently of this review. We compare
them with the expert's V7 codes on four dimensions that both describe:

  TASK                  <- lpwc:hasTask             (task slugs mapped to V7 values)
  PTM                   <- lpwc:hasMethod           (pre-trained models only)
  DATASET_EVAL          <- lpwc:usesDataset + datasets of lpwc:hasEvaluation
  ARTEFACT_AVAILABILITY <- lpwc:hasOfficialRepository / hasRepositoryReferences (value Code)

Neither source is error-free: LPWC is incomplete and partly automatic, and its task labels do
not apply the V7 subsumption rules. We therefore report, for each dimension,
  * confirmation rate: share of the LPWC assertions that the expert also coded;
  * enrichment rate:   share of the expert's codes that LPWC does not contain;
and, for the binary code-availability dimension, the 2x2 table, agreement and Cohen's kappa.
Every disagreement is written to lpwc_disagreements.csv for adjudication.

Usage:
  python 13_lpwc_reference.py            # uses data/lpwc_reference.json if present
  python 13_lpwc_reference.py --fetch    # (re)queries the LPWC SPARQL endpoint, then analyses

Outputs: lpwc_vs_expert.csv, lpwc_disagreements.csv, tab_lpwc_vs_expert.tex
"""

from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

from common import DATA, TYPE_OF_LABEL, read_csv, write_csv, write_tex_table

ENDPOINT = "https://linkedpaperswithcode.com/sparql"
P = "https://linkedpaperswithcode.com/property/"
CACHE = DATA / "lpwc_reference.json"
NOT_A_CODE = {"?", "nsp", "na", "none", ""}

# LPWC task slug -> V7 TASK value. Generic or non-RE slugs are ignored.
TASK_MAP = {
    "relation-classification": "RC", "few-shot-relation-classification": "RC",
    "zero-shot-relation-classification": "RC", "relation-classification-1": "RC",
    "joint-entity-and-relation-extraction": "RE", "zero-shot-relation-triplet-extraction": "RE",
    "relation-triplet-extraction": "RE", "joint-entity-and-relation-extraction-on": "RE",
    "named-entity-recognition-ner": "NER", "named-entity-recognition": "NER",
    "named-entity-recognition-1": "NER", "nested-named-entity-recognition": "NER",
    "entity-linking": "EL", "entity-typing": "ET",
    "coreference-resolution": "CR", "coreference-resolution-1": "CR",
    "event-extraction": "EventExtraction", "event-argument-extraction": "EventExtraction",
    "question-answering": "QA", "open-domain-question-answering": "QA",
    "reading-comprehension": "MRC", "machine-reading-comprehension": "MRC",
    "open-information-extraction": "OpenRE", "data-to-text-generation": "G2T",
    "slot-filling": "SlotFilling",
}
# V7 subsumption: a code implies the codes on the right (guideline section 4)
IMPLIES = {"RE": {"RC", "RI"}, "RC": {"RI"}, "MRC": {"QA"}, "QA": {"MRC"}, "NER": {"MD"}}

# LPWC method slug -> V7 PTM value
PTM_MAP = {
    "bert": "BERT", "roberta": "RoBERTa", "bart": "BART", "t5": "T5", "albert": "ALBERT",
    "gpt-3": "GPT3", "gpt": "GPT", "gpt-2": "GPT2", "gpt-4": "GPT4", "llama": "LLaMA",
    "glove": "GloVe", "word2vec": "Word2Vec", "elmo": "ELMo", "scibert": "SciBERT",
    "spanbert": "SpanBERT", "biobert": "BioBERT", "deberta": "DeBERTa", "xlnet": "XLNet",
    "electra": "ELECTRA", "luke": "LUKE", "ernie": "ERNIE", "transe": "TransE", "mt5": "mT5",
}


def sparql(query: str) -> list[dict]:
    req = urllib.request.Request(ENDPOINT, data=urllib.parse.urlencode({"query": query}).encode(),
                                 headers={"Accept": "application/sparql-results+json",
                                          "User-Agent": "scilex-re-review-scripts"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["results"]["bindings"]


def fetch() -> dict:
    meta = [r for r in read_csv("release_metadata.csv") if r["lpwc_paper"] not in ("", "NA")]
    uri2key = {r["lpwc_paper"]: r["zotero_key"] for r in meta}
    out: dict[str, dict] = {k: {"found": False, "task": [], "method": [], "dataset": [], "repo_official": [],
                                "repo_any": []} for k in uri2key.values()}
    uris = list(uri2key)
    for i in range(0, len(uris), 60):
        vals = " ".join(f"<{u}>" for u in uris[i:i + 60])
        q = f"""SELECT ?s ?kind ?o WHERE {{ VALUES ?s {{ {vals} }}
          {{ ?s a ?o . BIND("type" AS ?kind) }}
          UNION {{ ?s <{P}hasTask> ?o . BIND("task" AS ?kind) }}
          UNION {{ ?s <{P}hasMethod> ?o . BIND("method" AS ?kind) }}
          UNION {{ ?s <{P}usesDataset> ?d . ?d <http://purl.org/dc/terms/title> ?o . BIND("dataset" AS ?kind) }}
          UNION {{ ?s <{P}hasEvaluation> ?e . ?e <{P}hasDataset> ?d . ?d <http://purl.org/dc/terms/title> ?o .
                   BIND("dataset" AS ?kind) }}
          UNION {{ ?s <{P}hasOfficialRepository> ?o . BIND("repo_official" AS ?kind) }}
          UNION {{ ?s <{P}hasRepositoryReferences> ?o . BIND("repo_any" AS ?kind) }}
          UNION {{ ?s <{P}hasRepository> ?o . BIND("repo_any" AS ?kind) }} }}"""
        for b in sparql(q):
            rec = out[uri2key[b["s"]["value"]]]
            kind, val = b["kind"]["value"], b["o"]["value"]
            if kind == "type":
                rec["found"] = True
            elif val not in rec[kind]:
                rec[kind].append(val if kind in ("dataset", "repo_official", "repo_any") else val.rsplit("/", 1)[1])
    CACHE.write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
    return out


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def expert_codes() -> tuple[dict, dict]:
    """zotero key -> {dimension: set of normalised values} (human codes only), and paper types."""
    codes, types = {}, {}
    for r in read_csv("release_tags.csv"):
        d = defaultdict(set)
        for t in r["tags"].split(";"):
            if ":" not in t:
                continue
            dim, val = t.split(":", 1)
            if dim.endswith("-AUTO") or val.strip().lower() in NOT_A_CODE:
                continue
            d[dim].add(val.strip())
        codes[r["zotero_key"]] = d
        types[r["zotero_key"]] = sorted({TYPE_OF_LABEL.get(v) for v in d.get("PAPER_TYPE", ())} - {None})
    return codes, types


def norm_task(v: str) -> str:
    """Case variants and V6 names of the expert's TASK codes -> V7 value."""
    s = slug(v)
    alias = {"relationextraction": "RE", "endtoendre": "RE", "relclassif": "RC", "relationclassification": "RC",
             "namedentityrecognition": "NER", "questionanswering": "QA", "coreferenceresolution": "CR",
             "entitylinking": "EL", "eventextraction": "EventExtraction", "openre": "OpenRE",
             "slotfilling": "SlotFilling", "evidenceextraction": "EvidenceExtraction"}
    return alias.get(s, {"re": "RE", "rc": "RC", "ri": "RI", "ner": "NER", "el": "EL", "et": "ET", "cr": "CR",
                         "md": "MD", "qa": "QA", "mrc": "MRC", "g2t": "G2T", "ed": "ED"}.get(s, v))


def close(a: str, b: str) -> bool:
    """Dataset names: equal after normalisation, or one is the other plus a version suffix.
    An abbreviation in parentheses counts as a name ('Adverse Drug Events (ADE) Corpus' = ADE)."""
    na = {slug(a)} | {slug(x) for x in re.findall(r"\(([^)]+)\)", a)}
    nb = {slug(b)} | {slug(x) for x in re.findall(r"\(([^)]+)\)", b)}
    return any(x == y or (min(len(x), len(y)) >= 4 and (x.startswith(y) or y.startswith(x))) for x in na for y in nb)


def origin_of_papers() -> dict[str, str]:
    """zotero key -> 'v1' (paper of the first version) or 'new', from 07_v1_vs_release outputs."""
    import importlib.util
    from common import OUT
    spec = importlib.util.spec_from_file_location("v1rel", DATA.parent / "07_v1_vs_release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    status = {r["release_key"]: r["status"] for r in read_csv_out(OUT / "paper_status_by_paper.csv")}
    by_doi, by_title = {}, {}
    for e in mod.entries(DATA / "corpus_release.bib"):
        st = status.get(e["key"], "")
        org = "v1" if st.startswith("kept") else "new" if st.startswith("new") else ""
        if e["doi"]:
            by_doi[e["doi"]] = org
        by_title[slug(e.get("title", ""))] = org
    out = {}
    for r in read_csv("release_tags.csv"):
        out[r["zotero_key"]] = by_doi.get(r["doi"].lower()) or by_title.get(slug(r["title"]), "")
    return out


def read_csv_out(path) -> list[dict]:
    import csv
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    lp = fetch() if "--fetch" in sys.argv or not CACHE.exists() else json.loads(CACHE.read_text(encoding="utf-8"))
    codes, types = expert_codes()
    origins = origin_of_papers()
    by_origin = defaultdict(Counter)
    stats = defaultdict(Counter)
    disagreements = []
    code_table = Counter()

    for key, rec in lp.items():
        if not rec["found"] or key not in codes:
            continue
        ex = codes[key]
        org = origins.get(key) or "unknown"
        ptype = "|".join(types.get(key, [])) or "untyped"

        # TASK
        ref = {TASK_MAP[t] for t in rec["task"] if t in TASK_MAP}
        if ref and ex.get("TASK"):
            mine = {norm_task(v) for v in ex["TASK"]}
            mine_closed = set(mine)
            for v in mine:
                mine_closed |= IMPLIES.get(v, set())
            for v in ref:
                ok = v in mine_closed
                stats["TASK"]["ref_assertions"] += 1
                stats["TASK"]["confirmed"] += ok
                by_origin[("TASK", org)]["n"] += 1
                by_origin[("TASK", org)]["ok"] += ok
                if not ok:
                    disagreements.append({"zotero_key": key, "type": ptype, "dimension": "TASK", "lpwc": v,
                                          "expert": "|".join(sorted(mine)), "direction": "lpwc_only"})
            ref_closed = set(ref)
            for v in ref:
                ref_closed |= IMPLIES.get(v, set())
            comparable = {v for v in mine if v in set(TASK_MAP.values()) | {"RI", "MD"}}
            stats["TASK"]["expert_codes"] += len(comparable)
            stats["TASK"]["enriched"] += len(comparable - ref_closed)
            stats["TASK"]["papers"] += 1

        # PTM
        ref = {PTM_MAP[m] for m in rec["method"] if m in PTM_MAP}
        if rec["method"] and ex.get("PTM") is not None and (ref or ex.get("PTM")):
            mine = {slug(v) for v in ex.get("PTM", ())}
            for v in ref:
                ok = any(m.startswith(slug(v)) for m in mine)
                stats["PTM"]["ref_assertions"] += 1
                stats["PTM"]["confirmed"] += ok
                by_origin[("PTM", org)]["n"] += 1
                by_origin[("PTM", org)]["ok"] += ok
                if not ok:
                    disagreements.append({"zotero_key": key, "type": ptype, "dimension": "PTM", "lpwc": v,
                                          "expert": "|".join(sorted(ex.get("PTM", ()))), "direction": "lpwc_only"})
            stats["PTM"]["expert_codes"] += len(mine)
            stats["PTM"]["enriched"] += sum(1 for m in mine if not any(m.startswith(slug(v)) for v in ref))
            stats["PTM"]["papers"] += 1

        # DATASET_EVAL
        if rec["dataset"] and ex.get("DATASET_EVAL"):
            mine = ex["DATASET_EVAL"]
            for d in rec["dataset"]:
                ok = any(close(d, m) for m in mine)
                stats["DATASET_EVAL"]["ref_assertions"] += 1
                stats["DATASET_EVAL"]["confirmed"] += ok
                by_origin[("DATASET_EVAL", org)]["n"] += 1
                by_origin[("DATASET_EVAL", org)]["ok"] += ok
                if not ok:
                    disagreements.append({"zotero_key": key, "type": ptype, "dimension": "DATASET_EVAL", "lpwc": d,
                                          "expert": "|".join(sorted(mine)), "direction": "lpwc_only"})
            stats["DATASET_EVAL"]["expert_codes"] += len(mine)
            stats["DATASET_EVAL"]["enriched"] += sum(1 for m in mine if not any(close(d, m) for d in rec["dataset"]))
            stats["DATASET_EVAL"]["papers"] += 1

        # ARTEFACT_AVAILABILITY = Code (binary)
        av = ex.get("ARTEFACT_AVAILABILITY")
        if av:
            e = any(v.lower() == "code" for v in av)
            r = bool(rec["repo_official"] or rec["repo_any"])
            code_table[(e, r)] += 1
            if r:
                by_origin[("CODE", org)]["n"] += 1
                by_origin[("CODE", org)]["ok"] += e
            if e != r:
                disagreements.append({"zotero_key": key, "type": ptype, "dimension": "ARTEFACT_AVAILABILITY",
                                      "lpwc": "Code" if r else "no repository",
                                      "expert": "|".join(sorted(av)), "direction": "lpwc_only" if r else "expert_only"})

    rows = []
    for dim in ("TASK", "PTM", "DATASET_EVAL"):
        s = stats[dim]
        rows.append({"dimension": dim, "papers": s["papers"], "lpwc_assertions": s["ref_assertions"],
                     "confirmed": s["confirmed"],
                     "confirmation_rate": round(s["confirmed"] / s["ref_assertions"], 3) if s["ref_assertions"] else "",
                     "expert_codes": s["expert_codes"], "not_in_lpwc": s["enriched"],
                     "enrichment_rate": round(s["enriched"] / s["expert_codes"], 3) if s["expert_codes"] else "",
                     "agreement": "", "kappa": ""})
    n = sum(code_table.values())
    if n:
        po = (code_table[(True, True)] + code_table[(False, False)]) / n
        pe_yes = (code_table[(True, True)] + code_table[(True, False)]) / n
        pr_yes = (code_table[(True, True)] + code_table[(False, True)]) / n
        pe = pe_yes * pr_yes + (1 - pe_yes) * (1 - pr_yes)
        kappa = (po - pe) / (1 - pe) if pe < 1 else float("nan")
        rows.append({"dimension": "ARTEFACT_AVAILABILITY (Code)", "papers": n,
                     "lpwc_assertions": code_table[(True, True)] + code_table[(False, True)],
                     "confirmed": code_table[(True, True)],
                     "confirmation_rate": round(code_table[(True, True)] / max(1, pr_yes * n), 3),
                     "expert_codes": code_table[(True, True)] + code_table[(True, False)],
                     "not_in_lpwc": code_table[(True, False)],
                     "enrichment_rate": round(code_table[(True, False)] / max(1, pe_yes * n), 3),
                     "agreement": round(po, 3), "kappa": round(kappa, 3),
                     "table": {f"expert={a},lpwc={b}": c for (a, b), c in code_table.items()}})
    write_csv("lpwc_vs_expert.csv", [{k: v for k, v in r.items() if k != "table"} for r in rows])
    titles = {r["zotero_key"]: r["title"] for r in read_csv("release_metadata.csv")}
    lpwc_uri = {r["zotero_key"]: r["lpwc_paper"] for r in read_csv("release_metadata.csv")}
    for d in disagreements:
        d["title"] = " ".join(titles.get(d["zotero_key"], "").split())
        d["lpwc_paper"] = lpwc_uri.get(d["zotero_key"], "")
        d["adjudication"] = ""  # to fill in: expert | lpwc | both_acceptable | unclear
    write_csv("lpwc_disagreements.csv", disagreements)
    for r in rows:
        print(r)
    write_csv("lpwc_vs_expert_by_origin.csv", [{"dimension": d, "origin": o, "lpwc_assertions": c["n"],
                                               "confirmed": c["ok"], "rate": round(c["ok"] / c["n"], 3)}
                                              for (d, o), c in sorted(by_origin.items())])
    for (d, o), c in sorted(by_origin.items()):
        print(d, o, c["ok"], "/", c["n"])
    print("found in LPWC:", sum(1 for r in lp.values() if r["found"]), "of", len(lp), "| disagreements:", len(disagreements),
          Counter(d["dimension"] for d in disagreements))

    label = {"TASK": "Task", "PTM": "Pre-trained model", "DATASET_EVAL": "Evaluation datasets",
             "ARTEFACT_AVAILABILITY (Code)": "Code released"}
    write_tex_table(
        "tab_lpwc_vs_expert.tex",
        ["Dimension", "Papers", "LPWC links", "Confirmed by expert", "Expert codes", "Not in LPWC"],
        [[label[r["dimension"]], r["papers"], r["lpwc_assertions"],
          f"{r['confirmed']} ({100 * r['confirmation_rate']:.0f}\\%)" if r["confirmation_rate"] != "" else "--",
          r["expert_codes"],
          f"{r['not_in_lpwc']} ({100 * r['enrichment_rate']:.0f}\\%)" if r["enrichment_rate"] != "" else "--"]
         for r in rows],
        r"\textcolor{green!50!black}{Expert codes compared with an independent reference, Linked Papers With Code (LPWC), on the papers of the release found in LPWC. \emph{Confirmed}: LPWC links (task, pre-trained model, evaluation dataset, code repository) that the expert also coded, after mapping LPWC names to V7 values and applying the V7 subsumption rules. \emph{Not in LPWC}: expert codes that LPWC does not contain. Disagreements are adjudicated in the supplementary file \texttt{lpwc\_disagreements.csv}.}",
        "tab:lpwc_vs_expert", align="lrrrrr")


if __name__ == "__main__":
    main()
