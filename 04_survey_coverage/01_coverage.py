"""Coverage of the surveys of the corpus compared with the corpus of this review.

For each survey S of year y, its references (DOIs, matched to the corpus through Semantic
Scholar CorpusIds so that arXiv and published versions coincide) are compared with the papers
included in this review:
- refs        references retrieved / reference count announced by Semantic Scholar
- in corpus   references that are papers of this review (share of the references)
- recall      share of the corpus papers S could have cited (published in or before y, other
              than S) that S cites, overall and for dataset and model papers
Union over all surveys: corpus papers cited by no survey (by type and period), and papers cited
by at least MIN_SURVEYS surveys, published since 2019, that are not in this review.

Inputs: data/corpus.csv, data/survey_refs.json, data/s2_ids.json (00_freeze_inputs.py)
Outputs: outputs/survey_coverage.csv, outputs/corpus_uncited.csv,
         outputs/cited_not_in_corpus.csv, outputs/tab_survey_coverage.tex, outputs/summary.json
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "outputs"
OUT.mkdir(exist_ok=True)
MIN_SURVEYS = 3
SINCE = 2019

# Surveys compared (Zotero keys). VSKIA7VB (Bassignana & Plank 2022) is typed Benchmark but
# coded as a survey. Papers typed "Review or State of the art" are kept when the
# expert coded them as surveys; excluded: papers whose survey dimensions are NA (dataset or
# model papers mistyped), two papers outside RE (XEPKERPR industry KGs, M7ETV86F ORKG), a
# research paper with 3 references (KZMYRNGX), shared-task and cross-dataset papers
# (L77WIUIK, RSHSIG9S), and the first version of this review (IWSVLPIS), used as reference.
SURVEYS = ["SH68EXH2", "J76LCAYB", "BAJ6JLV8", "FE64EA5S", "C35UG4R5", "GPPDT5F7", "S3PGNJ74",
           "PX4BEAFB", "CXA5CK5G", "V9W7W644", "KIH6ILEG", "I2DAH8IW", "KHBIVBUH", "NFCIK69H",
           "YM83754K", "CJ9K9DK2", "TEUT5R7Q", "Y8ERMYGP", "ILTZ7IUU", "3PPZP3RF", "N5NLIBHM",
           "LLNGKF6M", "VSKIA7VB", "P63NXF48", "52UUQ6ML", "5DAANEKT", "T8ZJ73VR"]
# The eight surveys presented as SLRs in the first version (Table survey_overview); 5DAANEKT
# and T8ZJ73VR were added to the Zotero group on 2026-11-18 for this comparison.
FIRST_VERSION_SLR = {"V9W7W644", "I2DAH8IW", "P63NXF48", "VSKIA7VB", "52UUQ6ML", "TEUT5R7Q",
                     "5DAANEKT", "T8ZJ73VR"}
OWN = "IWSVLPIS"
TYPES = {"Dataset": "datasets", "Model or Method": "models", "Benchmark": "benchmarks",
         "Review or State of the art": "surveys"}


def methodology(tags: str) -> str:
    """V7 code when present and conclusive, else the V6 binary code."""
    t = set(tags.split("|"))
    if "SURVEY_METHODOLOGY:FullSLR" in t:
        return "Full SLR"
    if "SURVEY_METHODOLOGY:PartialSLR" in t:
        return "Partial SLR"
    if "SURVEY_METHODO_BIN:1" in t and "SURVEY_METHODOLOGY:None" not in t:
        return "SLR (V6)"
    if "SURVEY_METHODOLOGY:None" in t:
        return "None"
    return "to code"


def main() -> None:
    corpus = list(csv.DictReader((DATA / "corpus.csv").open(encoding="utf-8")))
    refs = json.loads((DATA / "survey_refs.json").read_text(encoding="utf-8"))
    ids = json.loads((DATA / "s2_ids.json").read_text(encoding="utf-8"))

    def ntitle(t) -> str:
        return re.sub(r"[^a-z0-9]", "", (t or "").lower())

    def raw_key(doi: str):
        i = ids.get(doi) or {}
        return i.get("corpus_id") or doi

    # titles of corpus papers -> their key, so that versions Semantic Scholar keeps apart
    # (arXiv preprint vs. published paper) still match the corpus paper
    title_key = {}
    for c in corpus:
        if c["doi"]:
            for t in (c["title"], (ids.get(c["doi"]) or {}).get("title")):
                if t and len(ntitle(t)) > 15:
                    title_key.setdefault(ntitle(t), raw_key(c["doi"]))

    def key(doi: str):
        """Identity of a paper: CorpusId (else DOI), unified with the corpus paper of same title."""
        t = ntitle((ids.get(doi) or {}).get("title"))
        return title_key.get(t) or raw_key(doi)

    # one entry per distinct corpus paper (the Zotero group holds a few duplicates)
    papers, by_key = {}, {}
    for c in corpus:
        if not c["doi"]:
            continue
        k = key(c["doi"])
        p = papers.setdefault(k, {"key": k, "doi": c["doi"], "title": c["title"],
                                  "year": int(c["year"]) if c["year"] else None, "types": set(),
                                  "zotero_keys": set()})
        p["types"] |= {TYPES[t] for t in c["paper_types"].split("|") if t in TYPES}
        p["zotero_keys"].add(c["zotero_key"])
        by_key[c["zotero_key"]] = p
    no_doi = sum(1 for c in corpus if not c["doi"])
    own = by_key[OWN]
    in_review = {k: p for k, p in papers.items() if k != own["key"]}

    rows, cited_by = [], defaultdict(set)
    meta = {c["zotero_key"]: c for c in corpus}
    for zk in SURVEYS:
        c, p = meta[zk], by_key[zk]
        r = refs.get(c["doi"], {})
        ref_keys = {key(d) for d in r.get("refs", [])}
        for k in ref_keys:
            cited_by[k].add(zk)
        y = p["year"]
        citable = {k: q for k, q in in_review.items() if k != p["key"] and q["year"] and q["year"] <= y}
        hit = {k for k in citable if k in ref_keys}

        def rec(t):
            pool = [k for k, q in citable.items() if t in q["types"]]
            return (sum(k in hit for k in pool), len(pool))

        rows.append({
            "zotero_key": zk, "year": y, "title": c["title"], "methodology": methodology(c["survey_tags"]),
            "slr_first_version": zk in FIRST_VERSION_SLR,
            "refs_retrieved": len(ref_keys), "s2_reference_count": r.get("s2_reference_count") or r.get("openalex_reference_count"),
            "refs_source": r.get("source"),
            "refs_in_corpus": len(ref_keys & set(in_review)),
            "citable": len(citable), "cited": len(hit),
            "recall": round(len(hit) / len(citable), 3) if citable and ref_keys else None,
            "datasets_cited": rec("datasets")[0], "datasets_citable": rec("datasets")[1],
            "models_cited": rec("models")[0], "models_citable": rec("models")[1],
            "citable_since_2019": sum(1 for q in citable.values() if q["year"] >= SINCE),
            "cited_since_2019": sum(1 for k in hit if citable[k]["year"] >= SINCE),
        })
    rows.sort(key=lambda r: (r["year"], r["title"]))
    with (OUT / "survey_coverage.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # first version of this review, same measures (its corpus is a subset of the revised one)
    own_refs = {key(d) for d in refs.get(own["doi"], {}).get("refs", [])}

    # corpus papers cited by no survey
    with_refs = [r for r in rows if r["refs_retrieved"]]
    uncited = [q for k, q in in_review.items() if not cited_by.get(k)]
    period = lambda y: "unknown" if not y else ("<2019" if y < 2019 else ("2019-2022" if y <= 2022 else "2023-2026"))
    by_period = Counter(period(q["year"]) for q in in_review.values())
    unc_period = Counter(period(q["year"]) for q in uncited)
    by_type = Counter(t for q in in_review.values() for t in q["types"])
    unc_type = Counter(t for q in uncited for t in q["types"])
    with (OUT / "corpus_uncited.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "types", "doi", "title"])
        for q in sorted(uncited, key=lambda q: (q["year"] or 0, q["title"])):
            w.writerow([q["year"], "|".join(sorted(q["types"])), q["doi"], q["title"]])

    # papers cited by several surveys, since 2019, not in this review
    missing = []
    for k, s in cited_by.items():
        if k in papers or len(s) < MIN_SURVEYS:
            continue
        info = next((v for v in ids.values() if v.get("corpus_id") == k), {})
        if (info.get("year") or 0) >= SINCE:
            missing.append({"surveys": len(s), "year": info.get("year"), "title": info.get("title"),
                            "doi": info.get("doi"), "arxiv": info.get("arxiv"), "cited_by": "|".join(sorted(s))})
    missing.sort(key=lambda m: (-m["surveys"], -(m["year"] or 0)))
    with (OUT / "cited_not_in_corpus.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["surveys", "year", "title", "doi", "arxiv", "cited_by"])
        w.writeheader()
        w.writerows(missing)

    union = set(cited_by)
    summary = {
        "corpus_papers_with_doi": len(in_review), "corpus_records_without_doi": no_doi,
        "surveys_compared": len(rows), "surveys_with_references": len(with_refs),
        "surveys_slr_v7": [r["zotero_key"] for r in rows if r["methodology"] in ("Full SLR", "Partial SLR")],
        "surveys_slr_v6_only": [r["zotero_key"] for r in rows if r["methodology"] == "SLR (V6)"],
        "surveys_to_code": [r["zotero_key"] for r in rows if r["methodology"] == "to code"],
        "median_recall": sorted(r["recall"] for r in with_refs if r["recall"] is not None)[len(with_refs) // 2],
        "max_recall": max((r["recall"] or 0, r["zotero_key"]) for r in with_refs),
        "corpus_cited_by_some_survey": len(in_review) - len(uncited),
        "corpus_uncited": len(uncited),
        "uncited_by_period": {p: f"{unc_period[p]}/{by_period[p]}" for p in sorted(by_period)},
        "uncited_by_type": {t: f"{unc_type[t]}/{by_type[t]}" for t in sorted(by_type)},
        "cited_by_ge3_surveys_since_2019_not_in_corpus": len(missing),
        "survey_refs_distinct": len(union), "survey_refs_in_corpus": len(union & set(in_review)),
        "own_v1_refs": len(own_refs), "own_v1_refs_in_corpus": len(own_refs & set(in_review)),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))

    # LaTeX table
    def pct(a, b):
        return f"{a}/{b} ({100 * a / b:.0f}\\%)" if b else "--"

    lines = [
        "% Generated by supplementary_files/survey_coverage/01_coverage.py -- do not edit by hand.",
        r"\begin{table*}[ht!]", r"\centering", r"\scriptsize", r"\setlength{\tabcolsep}{3pt}",
        r"\caption{\textcolor{green!50!black}{Coverage of the surveys of our corpus compared with the "
        r"papers included in this review. Refs: references retrieved with a DOI (count announced "
        r"by Semantic Scholar or OpenAlex in parentheses). In corpus: references that are papers of this review. Recall: share of the "
        r"papers of this review published up to the survey's year that the survey cites, overall, "
        r"for dataset and for model papers, and for papers published since 2019. "
        r"SLR: methodology as coded in the annotation (Full/Partial; V6 = binary code of the first "
        r"version; ? = to be coded). $\dagger$: presented as an SLR in the first version of this review.}}",
        r"\label{tab:survey_coverage}",
        r"\resizebox{\textwidth}{!}{", r"\begin{tabular}{|c|p{6.4cm}|c|r|r|r|r|r|r|}", r"\hline",
        r"\textbf{Year} & \textbf{Survey} & \textbf{SLR} & \textbf{Refs} & \textbf{In corpus} & "
        r"\textbf{Recall} & \textbf{Datasets} & \textbf{Models} & \textbf{Since 2019} \\", r"\hline",
    ]
    # cite keys of the article's bibliography, matched on DOI (optional)
    bib = HERE.parent / "00_corpus" / "article_references.bib"
    cite = {}
    if bib.exists():
        for e in re.split(r"\n@", bib.read_text(encoding="utf-8")):
            k = re.match(r"\w+\{([^,]+),", e)
            d = re.search(r"doi\s*=\s*\{([^}]+)\}", e, re.I)
            t = re.search(r"\btitle\s*=\s*\{(.*?)\},?\n", e, re.S)
            if k and d:
                cite.setdefault(d.group(1).strip().lower(), k.group(1).strip())
            if k and t:  # fallback on the title (entries without a DOI)
                cite.setdefault(re.sub(r"[^a-z0-9]", "", re.sub(r"\[a-zA-Z]+", "", t.group(1)).lower()), k.group(1).strip())
    slr = {"Full SLR": "Full", "Partial SLR": "Partial", "SLR (V6)": "V6", "None": "", "to code": "?"}
    for r in rows:
        t = r["title"].replace("&", r"\&").replace("_", r"\_")
        t = (t[:58] + r"\ldots") if len(t) > 60 else t
        ck = cite.get(meta[r["zotero_key"]]["doi"]) or cite.get(re.sub(r"[^a-z0-9]", "", r["title"].lower()))
        if ck:
            t += f"~\\cite{{{ck}}}"
        if r["refs_retrieved"]:
            n = f"{r['refs_retrieved']}" + (f" ({r['s2_reference_count']})" if r["s2_reference_count"] else "")
            cells = [n, str(r["refs_in_corpus"]), pct(r["cited"], r["citable"]),
                     pct(r["datasets_cited"], r["datasets_citable"]), pct(r["models_cited"], r["models_citable"]),
                     pct(r["cited_since_2019"], r["citable_since_2019"])]
        else:
            cells = ["--"] * 6
        mark = r"$^\dagger$" if r["slr_first_version"] in (True, "True") else ""
        lines.append(f"{r['year']} & {t}{mark} & {slr[r['methodology']]} & " + " & ".join(cells) + r" \\")
    lines += [r"\hline", r"\end{tabular}}", r"\end{table*}", ""]
    (OUT / "tab_survey_coverage.tex").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
