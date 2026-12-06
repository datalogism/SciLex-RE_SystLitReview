"""Freeze the inputs of the survey-coverage analysis (authors only; readers use data/).

Sources
- Zotero group of the review (zotero_source.yml of the SciLEx folder Survey2026), read live:
  papers, DOIs, tags, collections (= contribution types)
- SciLEx review folder Survey2026:
  output/Survey2026/citations_cache.json    -> reference DOIs of each paper (SciLEx citations job)
- Semantic Scholar Graph API (public, no key): external ids of every DOI, so that an arXiv DOI
  and the published DOI of the same paper are matched (CorpusId), plus the references of the
  surveys for which the SciLEx cache is empty.
- OpenAlex (public): references of the surveys still without any.

Outputs (data/): corpus.csv, survey_refs.json, s2_ids.json, MANIFEST.json

    python 00_freeze_inputs.py --from-scilex   (2026-11-24 refreeze)
rebuilds corpus.csv from the review's local aggregated_results.csv instead of Zotero (items discarded by a person,
DELETED_BY:<ORCID>, e.g. duplicate Zotero items, are left out; types = typed collections + PAPER_TYPE tags) and writes
survey_codes.json (validated codes of the surveys: DIM:value tags, without -AUTO proposals and '?'); survey_refs.json
and s2_ids.json are kept (the surveys compared are unchanged), so no API is called.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)
_ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
SRC = Path(_ARGS[0] if _ARGS else r"C:\Users\doccr\SciLEx\Survey2026")
OUTDIR = SRC / "output" / "Survey2026"
S2 = "https://api.semanticscholar.org/graph/v1"
OWN_DOI = "10.48550/arxiv.2511.03610"  # first version of this review

csv.field_size_limit(10**9)


def norm_doi(d: str) -> str:
    d = d.strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return "" if d in ("na", "nan", "none") else d  # SciLEx writes a missing DOI as NA


def year_of(date: str) -> int | None:
    m = re.search(r"(19|20)\d\d", date)
    return int(m.group(0)) if m else None


def s2_post(path: str, ids: list[str], fields: str) -> list:
    req = urllib.request.Request(f"{S2}{path}?fields={fields}", data=json.dumps({"ids": ids}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "survey-coverage-script"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # rate limit: back off
            time.sleep(3 * (attempt + 1))
            err = e
    raise RuntimeError(err)


def s2_get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "survey-coverage-script"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            time.sleep(3 * (attempt + 1))
        except Exception:
            time.sleep(3 * (attempt + 1))
    return {}


def zotero_corpus() -> list[dict]:
    """All top-level items of the review's Zotero group; paper type = collection or PAPER_TYPE tag.
    The API key is read from the SciLEx key file and never written to data/."""
    src = {l.split(":", 1)[0].strip(): l.split(":", 1)[1].strip().strip("'\"")
           for l in (SRC / "zotero_source.yml").read_text(encoding="utf-8").splitlines() if ":" in l}
    keys = (Path.home() / ".config" / "scilex" / "keys.yml").read_text(encoding="utf-8")
    api_key = re.search(r"Zotero:\s*\n(?:\s+\w+:.*\n)*?\s+api_key:\s*(\S+)", keys).group(1)
    base = f"https://api.zotero.org/groups/{src['library_id']}"

    def get(url):
        req = urllib.request.Request(url, headers={"Zotero-API-Key": api_key, "Zotero-API-Version": "3"})
        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.load(r), r.headers
            except Exception as e:
                err = e
                time.sleep(5 * (attempt + 1))
        raise RuntimeError(err)

    cols, _ = get(f"{base}/collections?limit=100")
    col_name = {c["key"]: c["data"]["name"] for c in cols}
    items, start = [], 0
    while True:
        page, headers = get(f"{base}/items/top?limit=100&start={start}")
        items += page
        start += 100
        if start >= int(headers.get("Total-Results", 0)):
            break
    corpus = []
    for it in items:
        d = it["data"]
        if d["itemType"] in ("note", "attachment"):
            continue
        tags = [t["tag"] for t in d.get("tags", [])]
        types = {t.split(":", 1)[1] for t in tags if t.startswith("PAPER_TYPE:")}
        types |= {col_name[c] for c in d.get("collections", []) if c in col_name}
        survey_tags = sorted({t for t in tags if t.startswith(("SURVEY_METHODOLOGY:", "SURVEY_METHODO_BIN:", "SURVEY_TYPE:"))})
        corpus.append({"zotero_key": d["key"], "doi": norm_doi(d.get("DOI") or ""), "title": d["title"].strip(),
                       "year": year_of(d.get("date", "")) or "", "item_type": d["itemType"],
                       "paper_types": "|".join(sorted(types)), "survey_tags": "|".join(survey_tags)})
    return corpus


COLLECTIONS = ("Model or Method", "Dataset", "Benchmark", "Review or State of the art")
SURVEY_DIMS = ("SURVEY_TYPE", "SURVEY_METHODOLOGY", "SURVEY_METHODO_BIN", "TASK", "COVERAGE_START", "COVERAGE_END",
               "SW_COVERAGE", "DATASET_MODEL_INTERACTION", "REPORTS")


def scilex_corpus() -> tuple[list[dict], dict]:
    """Papers of the review from the local aggregated_results.csv, and the validated survey codes of each."""
    rows = list(csv.DictReader((OUTDIR / "aggregated_results.csv").open(encoding="utf-8"), delimiter=";"))
    corpus, codes = [], {}
    for r in rows:
        tags = [t.strip() for t in (r.get("tags") or "").split(";") if t.strip()]
        if any(t.startswith("DELETED_BY:") and not t.startswith("DELETED_BY:filter:") for t in tags):
            continue
        colls = {c.strip().split(" / ")[0] for c in (r.get("zotero_collections") or "").split(";")}
        types = {t.split(":", 1)[1] for t in tags if t.startswith("PAPER_TYPE:")} | (colls & set(COLLECTIONS))
        survey_tags = sorted({t for t in tags if t.startswith(("SURVEY_METHODOLOGY:", "SURVEY_METHODO_BIN:", "SURVEY_TYPE:"))})
        corpus.append({"zotero_key": r["zotero_key"], "doi": norm_doi(r.get("DOI") or ""), "title": (r["title"] or "").strip(),
                       "year": year_of(r.get("date", "")) or "", "item_type": r.get("itemType", ""),
                       "paper_types": "|".join(sorted(types)), "survey_tags": "|".join(survey_tags)})
        c = {}
        for t in tags:
            dim, _, val = t.partition(":")
            val = val.strip()
            if dim in SURVEY_DIMS and val and val != "?" and val not in c.setdefault(dim, []):
                c[dim].append(val)
        codes[r["zotero_key"]] = {k: v for k, v in c.items() if v}
    return corpus, codes


def main() -> None:
    if "--from-scilex" in sys.argv:
        corpus, codes = scilex_corpus()
        with (DATA / "corpus.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(corpus[0]))
            w.writeheader()
            w.writerows(corpus)
        (DATA / "survey_codes.json").write_text(json.dumps(codes, indent=1, ensure_ascii=False), encoding="utf-8")
        manifest = {"source_folder": str(SRC.name), "source": "local aggregated_results.csv (--from-scilex)",
                    "own_doi": OWN_DOI, "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in sorted(DATA.glob("*")) if p.name != "MANIFEST.json"}}
        (DATA / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        print(f"{len(corpus)} papers (from {OUTDIR / 'aggregated_results.csv'}); survey_refs.json and s2_ids.json kept")
        return
    corpus = zotero_corpus()
    with (DATA / "corpus.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(corpus[0]))
        w.writeheader()
        w.writerows(corpus)

    cache = {norm_doi(k): [norm_doi(x) for x in v] for k, v in
             json.loads((OUTDIR / "citations_cache.json").read_text(encoding="utf-8")).items()}
    # surveys: typed as reviews, or coded on the survey dimensions (e.g. a benchmark paper with a
    # survey part, such as Bassignana & Plank 2022)
    coded = lambda c: any(not t.endswith((":NA", ":?")) for t in c["survey_tags"].split("|") if t)
    surveys = {c["doi"] for c in corpus if c["doi"] and ("Review or State of the art" in c["paper_types"] or coded(c))}
    refs = {d: {"source": "scilex_cache", "refs": sorted(set(cache.get(d, [])))} for d in sorted(surveys)}

    # Semantic Scholar: reference count of each survey, and references when the cache is empty
    meta = {}
    sl = sorted(surveys)
    for i in range(0, len(sl), 400):
        for d, p in zip(sl[i:i + 400], s2_post("/paper/batch", [f"DOI:{d}" for d in sl[i:i + 400]],
                                                 "referenceCount,externalIds,year")):
            meta[d] = p or {}
    for d in sl:
        refs[d]["s2_reference_count"] = (meta.get(d) or {}).get("referenceCount")
        if not refs[d]["refs"]:
            got, off = [], 0
            while True:
                page = s2_get(f"{S2}/paper/DOI:{d}/references?fields=externalIds&limit=1000&offset={off}")
                data = page.get("data") or []
                for it in data:
                    ext = (it.get("citedPaper") or {}).get("externalIds") or {}
                    if ext.get("DOI"):
                        got.append(norm_doi(ext["DOI"]))
                    elif ext.get("ArXiv"):
                        got.append(f"10.48550/arxiv.{ext['ArXiv'].lower()}")
                if page.get("next") is None:
                    break
                off = page["next"]
                time.sleep(1.1)
            if got:
                refs[d] = {**refs[d], "source": "semantic_scholar", "refs": sorted(set(got))}
            time.sleep(1.1)
    # OpenAlex, when neither SciLEx nor Semantic Scholar returned references
    for d in sl:
        if refs[d]["refs"]:
            continue
        w = s2_get(f"https://api.openalex.org/works/doi:{d}?select=referenced_works")
        oa = [u.rsplit("/", 1)[-1] for u in w.get("referenced_works", [])]
        got = []
        for i in range(0, len(oa), 50):
            page = s2_get("https://api.openalex.org/works?per-page=50&select=doi,ids&filter=openalex:" + "|".join(oa[i:i + 50]))
            for x in page.get("results", []):
                if x.get("doi"):
                    got.append(norm_doi(x["doi"]))
            time.sleep(0.2)
        if got:
            refs[d] = {**refs[d], "source": "openalex", "refs": sorted(set(got)), "openalex_reference_count": len(oa)}
    (DATA / "survey_refs.json").write_text(json.dumps(refs, indent=1), encoding="utf-8")

    # External ids of every DOI involved (corpus + all survey references)
    all_dois = sorted({c["doi"] for c in corpus if c["doi"]} | {x for v in refs.values() for x in v["refs"]})
    ids = {}
    for i in range(0, len(all_dois), 400):
        chunk = all_dois[i:i + 400]
        for d, p in zip(chunk, s2_post("/paper/batch", [f"DOI:{d}" for d in chunk], "externalIds,title,year")):
            if p:
                ext = p.get("externalIds") or {}
                ids[d] = {"corpus_id": ext.get("CorpusId"), "doi": norm_doi(ext.get("DOI") or ""),
                          "arxiv": (ext.get("ArXiv") or "").lower(), "title": p.get("title"), "year": p.get("year")}
        time.sleep(1.1)
        print(f"s2 ids {min(i + 400, len(all_dois))}/{len(all_dois)}", flush=True)
    (DATA / "s2_ids.json").write_text(json.dumps(ids, indent=1), encoding="utf-8")

    manifest = {"source_folder": str(SRC.name), "own_doi": OWN_DOI, "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(DATA.glob("*")) if p.name != "MANIFEST.json"}}
    (DATA / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"{len(corpus)} papers, {len(surveys)} surveys, {len(all_dois)} DOIs, {len(ids)} resolved")


if __name__ == "__main__":
    main()
