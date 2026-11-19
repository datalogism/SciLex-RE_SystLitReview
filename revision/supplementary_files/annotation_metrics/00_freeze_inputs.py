"""Copy the inputs of the annotation analyses into ./data and record their SHA-256.

Run once by the authors; readers start from the frozen ./data folder.

    python 00_freeze_inputs.py --review   C:/Users/<you>/SciLEx/SurveyRE_ScilexV4 \
                               --release  C:/Users/<you>/SciLEx/Release_2026-11-18 \
                               --annotator C:/Users/<you>/PycharmProjects/SciLex-LmmAnnotator \
                               --v6-agreement <path>/krippendorff_alpha_masi_by_dim.csv                                --v1-bib ../SciLex_RE_SystLitReviewV1.bib                                --release-bib ../papers-all-20261118-112826.bib

Inputs and what is kept (no PDF, no full text, no API key):

- gold_v1.csv           human codes exported on 2026-11-14 (gold_eval/data/gold.csv)
- gold_v1_papers.csv    Zotero key -> DOI/title of the gold papers (from the gold .bib files)
- model_answers.jsonl   answers of every evaluated model on the gold papers
                        (gold_eval/work/projects/eval-*/annotations.jsonl; rationale and
                        evidence quotes are dropped, only key/tag/values/confidence kept)
- expert_decisions.jsonl every LLM proposal reviewed in SciLEx and the expert's decision
- grid_v7.csv           the V7 annotation grid
- release_tags.csv      the tags of the 385 papers of the 2026-11-18 release
- v6_agreement.csv      per-dimension Krippendorff alpha of the V6 cross-annotation study
- corpus_v1.bib         Zotero export of the first version (210 entries, V6 codes in keywords)
- corpus_release.bib    BibTeX export of the 2026-11-18 release (385 entries, V7 codes)
- grid_mapping_v6_v7.csv value-level rules translating V6 codes into V7 codes
- release_metadata.csv  bibliographic metadata of the release (year, venue type, access, DOI,
                        OpenCitations citing/cited counts, PapersWithCode/LPWC, code)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bib_entries(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"@\w+\{([^,]+),(.*?)\n\}", text, flags=re.S):
        body = m.group(2)
        field = lambda name: (re.search(name + r"\s*=\s*[{\"](.*?)[}\"],?\s*\n", body, flags=re.S | re.I) or [None, ""])[1]
        out.append({"key": m.group(1).strip(), "doi": field("doi").strip().lower(),
                    "title": re.sub(r"[{}]", "", field("title")).strip()})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", type=Path, required=True)
    ap.add_argument("--release", type=Path, required=True)
    ap.add_argument("--annotator", type=Path, required=True)
    ap.add_argument("--v6-agreement", type=Path, required=True)
    ap.add_argument("--v1-bib", type=Path, required=True)
    ap.add_argument("--release-bib", type=Path, required=True)
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    gold_dir = a.annotator / "experiments" / "gold_eval" / "data"

    shutil.copyfile(gold_dir / "gold.csv", DATA / "gold_v1.csv")
    papers = []
    for bib in sorted(gold_dir.glob("*.bib")):
        for e in bib_entries(bib):
            papers.append({**e, "paper_type": bib.stem})
    with (DATA / "gold_v1_papers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["key", "paper_type", "doi", "title"], lineterminator="\n")
        w.writeheader()
        w.writerows(papers)

    with (DATA / "model_answers.jsonl").open("w", encoding="utf-8") as out:
        for ann in sorted((a.annotator / "experiments" / "gold_eval" / "work" / "projects").glob("eval-*/annotations.jsonl")):
            for line in ann.open(encoding="utf-8"):
                r = json.loads(line)
                keep = {k: r.get(k) for k in ("paper_key", "tag", "addressed", "values", "confidence", "model")}
                keep["project"] = ann.parent.name
                out.write(json.dumps(keep, ensure_ascii=False) + "\n")

    shutil.copyfile(a.review / "output" / a.review.name / "annotations" / "llm" / "decisions.jsonl",
                    DATA / "expert_decisions.jsonl")
    shutil.copyfile(a.review / "annotation_grid.csv", DATA / "grid_v7.csv")
    shutil.copyfile(a.v6_agreement, DATA / "v6_agreement.csv")
    shutil.copyfile(a.v1_bib, DATA / "corpus_v1.bib")
    shutil.copyfile(a.release_bib, DATA / "corpus_release.bib")
    shutil.copyfile(a.review / "grid_mapping_V7.csv", DATA / "grid_mapping_v6_v7.csv")

    rel = a.release / "output" / a.release.name / "aggregated_results.csv"
    with rel.open(encoding="utf-8") as f, (DATA / "release_tags.csv").open("w", newline="", encoding="utf-8") as g:
        w = csv.DictWriter(g, fieldnames=["zotero_key", "doi", "title", "tags"], lineterminator="\n")
        w.writeheader()
        for r in csv.DictReader(f, delimiter=";"):
            w.writerow({"zotero_key": r.get("zotero_key", ""), "doi": (r.get("DOI") or "").lower(),
                        "title": r.get("title", ""), "tags": r.get("tags", "")})

    # bibliographic metadata of the release, for the corpus overview (10_corpus_overview.py)
    keep = ["zotero_key", "title", "DOI", "date", "itemType", "rights", "publisher", "conferenceName",
            "journalAbbreviation", "zotero_collections", "lpwc_paper", "pwc_url", "github_repo",
            "code_repository", "crossref_cited_by"]
    with rel.open(encoding="utf-8") as f, (DATA / "release_metadata.csv").open("w", newline="", encoding="utf-8") as g:
        w = csv.DictWriter(g, fieldnames=keep + ["oc_citing", "oc_cited"], lineterminator="\n")
        w.writeheader()
        for r in csv.DictReader(f, delimiter=";"):
            extra = r.get("extra", "")
            count = lambda k: len(re.findall(r"'10\.", extra.split(f"'{k}':", 1)[1].split("]", 1)[0])) if f"'{k}':" in extra else ""
            w.writerow({**{k: r.get(k, "") for k in keep}, "oc_citing": count("citing"), "oc_cited": count("cited")})

    files = sorted(p for p in DATA.iterdir() if p.is_file() and p.name != "MANIFEST.json")
    manifest = {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "sources": {"review": a.review.name, "release": a.release.name,
                            "gold_manifest": json.loads((gold_dir / "MANIFEST.json").read_text(encoding="utf-8"))},
                "files": {p.name: sha256(p) for p in files}}
    (DATA / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(manifest["files"], indent=1))


if __name__ == "__main__":
    main()
