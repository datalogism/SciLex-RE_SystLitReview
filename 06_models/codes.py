"""Load the frozen snapshot (data/) with normalised V7 codes. Standard library only.

    from codes import load_papers
    papers = load_papers()            # list of dicts, one per Zotero item
    models = [p for p in papers if "models" in p["types"]]

Each paper: key, title, label (short title, else first author), year, doi, types (contribution types
from the Zotero collections, else PAPER_TYPE tags), citations, code (repository known), and for every
V7 dimension a list of normalised values ([] = not coded; NSP / NA recorded in p["_ns"][dim]).
Normalisation: case-insensitive match to the V7 vocabulary, V6 task names mapped to V7 (grid
mapping), bins 1E3 / 10^3 -> 3 (int), '?' and '-AUTO' proposals ignored. Tasks: subsumption
RE => RC => RI (V7 guideline); the raw task codes are kept in p["TASK_raw"].
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
MAPPING = HERE.parent / "03_annotation" / "data" / "grid_mapping_v6_v7.csv"
TYPES = {"Model or Method": "models", "Dataset": "datasets", "Benchmark": "benchmarks",
         "Review or State of the art": "surveys"}
SCALE = {"NB_DOC", "NB_SENT", "NB_TRIPLES", "NB_ENTITY", "NB_ENTITY_TYPE", "NB_REL_TYPE", "NB_MODEL"}
NOT_STATED = {"nsp", "na", "ns"}
SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹°", "01234567890")
TASK_ORDER = ["NER", "CR", "ET", "EL", "RI", "RC", "RE"]


def k(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def grid() -> list[dict]:
    return list(csv.DictReader((DATA / "grid_v7.csv").open(encoding="utf-8")))


def _vocab() -> dict[str, dict[str, str]]:
    out = {}
    for r in grid():
        vals = re.split(r"\s*[,;·]\s*|\s+…\s*", r["Allowed values"])
        vals = [re.sub(r"^(Text|Graph|Repr\.|Other):\s*", "", v).strip() for v in vals]
        out[r["tag"]] = {k(v): v for v in vals if v and "…" not in v and "(" not in v}
    out.setdefault("LANG", {})["en"] = "English"
    out.setdefault("KB_SOURCE", {})["mesh"] = "MeSH"
    out["PTM"].update({"bert": "BERT", "roberta": "RoBERTa", "scibert": "SciBERT", "glove": "GloVe",
                       "word2vec": "Word2Vec", "bart": "BART", "t5": "T5", "gpt2": "GPT2", "elmo": "ELMo"})
    return out


def _task_map() -> dict[str, str]:
    m = {}
    for r in csv.DictReader(MAPPING.open(encoding="utf-8")):
        if r["old_dimension"] == "TASK" and r["old_value"] != "*" and r["new_value"]:
            m[k(r["old_value"])] = r["new_value"]
    m.update({"re": "RE", "rc": "RC", "ri": "RI", "ner": "NER", "el": "EL", "cr": "CR", "et": "ET",
              "ed": "ED", "md": "MD", "g2t": "G2T", "qa": "QA", "mrc": "MRC", "openre": "OpenRE",
              "naryre": "NaryRE", "eventextraction": "EventExtraction", "evidenceextraction": "EvidenceExtraction",
              "slotfilling": "SlotFilling", "relationclassification": "RC", "endtoendre": "RE"})
    return m


def _bin(v: str):
    m = re.fullmatch(r"(?:1e|10\^?)(\d)", v.strip().lower().translate(SUP))
    return int(m.group(1)) if m else None


def _v6_fallback() -> tuple[dict, dict]:
    """First-version (V6) codes translated into V7 with the migration rules, by DOI and by title."""
    import importlib.util
    am = HERE.parent / "03_annotation"
    spec = importlib.util.spec_from_file_location("v1rel", am / "07_v1_vs_release.py")
    import sys
    sys.path.insert(0, str(am))
    v1rel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v1rel)
    exact, wildcard = v1rel.load_mapping()
    by_doi, by_title = {}, {}
    for e in v1rel.entries(am / "data" / "corpus_v1.bib"):
        c = v1rel.to_v7(v1rel.codes(e["keywords"]), exact, wildcard)
        if e["doi"]:
            by_doi.setdefault(e["doi"].lower(), c)
        by_title.setdefault(k(v1rel.clean(e["title"])), c)
    return by_doi, by_title


def load_papers(v6_fallback: bool = True) -> list[dict]:
    """With v6_fallback, a V7 dimension left empty takes the paper's migrated V6 value (first version);
    the dimensions filled this way are listed in p["_from_v6"]."""
    vocab, tmap = _vocab(), _task_map()
    v6_doi, v6_title = _v6_fallback() if v6_fallback else ({}, {})
    out = []
    for r in csv.DictReader((HERE.parent / "00_corpus" / "papers.csv").open(encoding="utf-8")):
        raw = defaultdict(list)
        for t in r["tags"].split(";"):
            dim, sep, val = t.partition(":")
            dim, val = dim.strip().upper(), val.strip()
            if sep and val and val != "?" and "-AUTO" not in dim and val not in raw[dim]:
                raw[dim].append(val)
        p = {"key": r["zotero_key"], "title": r["title"], "doi": r.get("DOI", "").lower(),
             "_ns": {}, "_raw": raw, "_from_v6": []}
        v6 = v6_doi.get(p["doi"]) if p["doi"] else None
        v6 = v6 or v6_title.get(k(r["title"]))
        if v6:
            for dim, vals in v6.items():
                vals = [v for v in vals if v != "?"]
                if vals and not raw.get(dim) and dim not in ("PAPER_TYPE",):
                    raw[dim] = list(vals)
                    p["_from_v6"].append(dim)
        y = re.search(r"(19|20)\d\d", r.get("date", ""))
        p["year"] = int(y.group(0)) if y else None
        first = (r.get("authors", "").split(";")[0].split(",")[0].split() or [""])[-1]
        p["label"] = r.get("shortTitle") or first or r["title"][:30]
        types = [TYPES[c.strip()] for c in r.get("zotero_collections", "").split(";") if c.strip() in TYPES]
        if not types:
            types = [TYPES[v] for v in raw.get("PAPER_TYPE", []) if v in TYPES]
        p["types"] = sorted(set(types))
        try:
            p["citations"] = int(float(r.get("crossref_cited_by") or "x"))
        except ValueError:
            p["citations"] = None
        p["code"] = bool(r.get("github_repo")) or "Code" in raw.get("ARTEFACT_AVAILABILITY", [])
        for dim, vals in raw.items():
            clean, ns = [], False
            for v in vals:
                if k(v) in NOT_STATED:
                    ns = True
                    continue
                if dim in SCALE:
                    b = _bin(v)
                    if b is not None and b not in clean:
                        clean.append(b)
                    continue
                if dim == "TASK":
                    v = tmap.get(k(v), None)
                    if not v:
                        continue
                v = vocab.get(dim, {}).get(k(v), v)
                if v not in clean:
                    clean.append(v)
            p[dim] = clean
            if ns and not clean:
                p["_ns"][dim] = True
        p["TASK_raw"] = list(p.get("TASK", []))
        t = set(p.get("TASK", []))
        if "RE" in t:
            t |= {"RC", "RI"}
        if "RC" in t:
            t.add("RI")
        p["TASK"] = [x for x in TASK_ORDER if x in t] + sorted(x for x in t if x not in TASK_ORDER)
        if {"Sentence", "Document"} <= set(p.get("GRANULARITY", [])):
            p["GRANULARITY"] = ["Both"]
        out.append(p)
    return out


def get(p: dict, dim: str) -> list:
    return p.get(dim, [])


def coded(papers: list[dict], dim: str) -> list[dict]:
    return [p for p in papers if get(p, dim)]
