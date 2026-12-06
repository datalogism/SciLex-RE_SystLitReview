"""Export the review from SciLEx: corpus.bib and corpus_extra.csv (run by the authors only).

    <SciLEx environment>/python export_from_scilex.py <path of the SciLEx review folder>

Readers do not need SciLEx: both files are provided, and bib_to_papers.py starts from them.

- corpus.bib        BibTeX export of the papers of the review, written by SciLEx's exporter
                    (scilex.export_to_bibtex). Items discarded by a person (code DELETED_BY:<ORCID>,
                    e.g. duplicate Zotero items) are left out; rule-based flags are only warnings.
- corpus_extra.csv  the bibliographic fields that SciLEx holds but its BibTeX export does not write:
                    full date, Zotero item type, venue, publisher, Zotero collections and CrossRef
                    citation count, by Zotero key.
"""

from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path

from scilex.export_to_bibtex import export_to_bibtex
from scilex.gui.services.extend import read_results

HERE = Path(__file__).resolve().parent
EXTRA = ["zotero_key", "date", "itemType", "journalAbbreviation", "conferenceName", "publisher",
         "zotero_collections", "crossref_cited_by"]


def main() -> None:
    review = Path(sys.argv[1])
    d = read_results(review / "output" / review.name / "aggregated_results.csv")
    d = d[d["zotero_key"].astype(str).str.fullmatch(r"[A-Z0-9]{8}")]
    discarded = d["tags"].fillna("").astype(str).apply(
        lambda t: any(x.strip().startswith("DELETED_BY:") and not x.strip().startswith("DELETED_BY:filter:")
                      for x in t.split(";")))
    d = d[~discarded]
    with tempfile.TemporaryDirectory() as scratch:
        (Path(scratch) / "export").mkdir()
        generated = export_to_bibtex(d.drop(columns=["paper_key"], errors="ignore"),
                                     {"output_dir": scratch, "collect_name": "export"})
        (HERE / "corpus.bib").write_text(Path(generated).read_text(encoding="utf-8"), encoding="utf-8")
    with (HERE / "corpus_extra.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(EXTRA)
        for _, r in d.iterrows():
            w.writerow(["" if str(r[c]) in ("nan", "NA", "None") else str(r[c]) for c in EXTRA])
    print(f"{len(d)} papers exported ({int(discarded.sum())} discarded items left out)")


if __name__ == "__main__":
    main()
