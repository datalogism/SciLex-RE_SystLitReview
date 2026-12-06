"""Turn the BibTeX export of the SciLEx review into the table of papers used by every analysis.

    python bib_to_papers.py [corpus.bib] [papers.csv]

Input:  corpus.bib   BibTeX export of the review made with SciLEx (one entry per paper; the
                     annotation codes are in the fields keywords, task, ptm and archi, the Zotero
                     key in eprint).
Output: papers.csv   one row per paper: zotero_key, title, shortTitle, authors, date, DOI, itemType,
                     journalAbbreviation, conferenceName, publisher, zotero_collections, tags,
                     crossref_cited_by, github_repo, pwc_url, abstract.

Standard library only. What SciLEx's BibTeX export does not carry:
the full publication date, the Zotero item type and collections, the venue and publisher of some
entry types, and the CrossRef citation count. They are read from corpus_extra.csv (same folder,
exported from SciLEx with the BibTeX file); without that file, the year stands for the date and the
contribution types are read from the PAPER_TYPE codes.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BS = chr(92)

COLUMNS = ["zotero_key", "title", "shortTitle", "authors", "date", "DOI", "itemType", "journalAbbreviation",
           "conferenceName", "publisher", "zotero_collections", "tags", "crossref_cited_by", "github_repo",
           "pwc_url", "abstract"]
ITEM_TYPE = {"article": "journalArticle", "inproceedings": "conferencePaper", "incollection": "bookSection",
             "book": "book", "misc": "preprint"}
# fields that SciLEx writes apart from the keywords, and the code prefix they stand for
TAG_FIELDS = {"task": "TASK:", "ptm": "PTM:", "archi": "ARCHI:", "hfdataset": "DATASET:",
              "framework": "FRAMEWORK:", "githubstars": "GITHUB_STARS:", "citingdatasets": "CITED_BY_DATASET:"}
# contribution type -> name of the Zotero collection of the review
COLLECTION = {"model": "Model or Method", "modelormethod": "Model or Method", "models": "Model or Method",
              "dataset": "Dataset", "datasets": "Dataset",
              "benchmark": "Benchmark", "benchmarks": "Benchmark",
              "review": "Review or State of the art", "survey": "Review or State of the art",
              "surveys": "Review or State of the art", "revieworstateoftheart": "Review or State of the art"}
LONG = {"textasciitilde{}": "~", "textasciicircum{}": "^", "textbackslash{}": BS}


def unescape(s: str) -> str:
    """Undo the escaping of SciLEx's BibTeX exporter."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == BS and i + 1 < len(s):
            for name, char in LONG.items():
                if s.startswith(name, i + 1):
                    out.append(char)
                    i += 1 + len(name)
                    break
            else:
                out.append(s[i + 1])
                i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def entries(text: str) -> list[dict]:
    """Entries of a BibTeX file: {"_type", "_key", field: raw value, ...}."""
    out = []
    for m in re.finditer(r"^@(\w+)\{([^,\s]+),", text, flags=re.M):
        e = {"_type": m.group(1).lower(), "_key": m.group(2)}
        i = m.end()
        while True:
            f = re.compile(r"\s*(\w+)\s*=\s*\{").match(text, i)
            if not f:
                break
            depth, j = 1, f.end()
            while depth:
                c = text[j]
                if c == BS:
                    j += 1
                elif c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                j += 1
            e[f.group(1).lower()] = text[f.end():j - 1]
            i = j + 1 if text[j:j + 1] == "," else j
        out.append(e)
    return out


def tags(e: dict) -> list[str]:
    out = []
    for field, prefix in TAG_FIELDS.items():
        out += [prefix + v.strip() for v in unescape(e.get(field, "")).split(", ") if v.strip()]
    out += [v.strip() for v in unescape(e.get("keywords", "")).split(", ") if v.strip()]
    return list(dict.fromkeys(out))


def collections(codes: list[str]) -> list[str]:
    out = []
    for t in codes:
        dim, _, val = t.partition(":")
        name = COLLECTION.get(re.sub(r"[^a-z]", "", val.lower()))
        if dim.strip().upper() == "PAPER_TYPE" and name and name not in out:
            out.append(name)
    return out


def main() -> None:
    bib = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "corpus.bib"
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "papers.csv"
    extra = {}
    extra_file = bib.parent / "corpus_extra.csv"
    if extra_file.exists():
        with extra_file.open(encoding="utf-8") as f:
            extra = {r["zotero_key"]: r for r in csv.DictReader(f)}
    rows = []
    for e in entries(bib.read_text(encoding="utf-8")):
        codes = tags(e)
        def get(name: str) -> str:
            v = unescape(e.get(name, "")).strip()
            return "" if v in ("nan", "NA", "None") else v

        row = {
            "zotero_key": get("eprint"), "title": get("title"), "shortTitle": get("shorttitle"),
            "authors": ";".join(a.strip() for a in get("author").split(" and ") if a.strip() and a != "Unknown"),
            "date": get("year"), "DOI": get("doi"), "itemType": ITEM_TYPE.get(e["_type"], "preprint"),
            "journalAbbreviation": get("journal"), "conferenceName": get("booktitle"),
            "publisher": get("publisher"), "zotero_collections": ";".join(collections(codes)),
            "tags": ";".join(codes), "crossref_cited_by": "",
            "github_repo": get("howpublished"), "pwc_url": get("pwcurl"), "abstract": get("abstract")}
        row.update({c: v for c, v in extra.get(row["zotero_key"], {}).items() if c in COLUMNS})
        rows.append(row)
    with target.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    untyped = sum(not r["zotero_collections"] for r in rows)
    print(f"{len(rows)} papers written to {target.name}; {untyped} without a contribution type")


if __name__ == "__main__":
    main()
