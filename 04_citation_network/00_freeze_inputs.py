"""Copy the inputs of the citation network into ./data and record their SHA-256.

Run once by the authors; readers rebuild the network from the frozen ./data folder (rebuild.py).

    python 00_freeze_inputs.py --review C:/Users/<you>/SciLEx/Survey2026

What is kept:

- review_papers.csv     the papers of the review, in the order of SciLEx's aggregated_results.csv
                        (the order gives the node ids): Zotero key, title, short title, date, DOI,
                        URL, Zotero collections and PAPER_TYPE codes. Items discarded by a person
                        (DELETED_BY:<ORCID>, e.g. duplicate Zotero items) are left out.
- citations_cache.json  DOI of a review paper -> DOIs of the works it cites
- citers_cache.json     DOI of a review paper -> DOIs of the works citing it
                        (OpenCitations / Semantic Scholar / Crossref, collected by SciLEx)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
COLUMNS = ["zotero_key", "title", "shortTitle", "date", "DOI", "url", "zotero_collections", "tags"]


def discarded(tags: str) -> bool:
    return any(t.strip().startswith("DELETED_BY:") and not t.strip().startswith("DELETED_BY:filter:")
               for t in (tags or "").split(";"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", type=Path, required=True)
    a = ap.parse_args()
    out = a.review / "output" / a.review.name
    DATA.mkdir(exist_ok=True)
    csv.field_size_limit(10 ** 9)
    rows = list(csv.DictReader((out / "aggregated_results.csv").open(encoding="utf-8"), delimiter=";"))
    kept = [r for r in rows if not discarded(r.get("tags"))]
    with (DATA / "review_papers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        for r in kept:
            tags = ";".join(t.strip() for t in (r.get("tags") or "").split(";") if t.strip().startswith("PAPER_TYPE:"))
            w.writerow([(r.get(c) or "") if c != "tags" else tags for c in COLUMNS])
    for name in ("citations_cache.json", "citers_cache.json"):
        shutil.copyfile(out / name, DATA / name)
    files = ["review_papers.csv", "citations_cache.json", "citers_cache.json"]
    manifest = {"frozen": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "papers": len(kept), "discarded_items_left_out": len(rows) - len(kept),
                "sha256": {n: hashlib.sha256((DATA / n).read_bytes()).hexdigest() for n in files}}
    (DATA / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
