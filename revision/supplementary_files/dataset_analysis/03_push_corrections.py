"""Correct codes of dataset papers in the review's Zotero group (reviewer comments on Section 5).

    python 03_push_corrections.py            # dry run
    python 03_push_corrections.py --apply    # write to Zotero

Each correction removes the wrong tags and adds the right ones; the other tags are kept. The group
id is read from zotero_source.yml of the SciLEx review folder (Survey2026) and the API key from
~/.config/scilex/keys.yml (never printed or stored). Updates use If-Unmodified-Since-Version, so a
concurrent change makes the update fail instead of being overwritten.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

REVIEW = Path(r"C:\Users\doccr\SciLEx\Survey2026")
CORRECTIONS = [  # (zotero key, label, remove, add, reason)
    ("ICZ8NUZR", "NYT10", ["LANG:Multi"], [],
     "English-only corpus (New York Times); 'Multi' was a coding error (rextra on Table 9)."),
    ("KVNCQTXA", "NYT-Multi", ["LANG:Multi"], [],
     "'Multi' refers to multiple overlapping triples, not to languages."),
    ("4ZTC677B", "TACRED", ["TASK:Re", "TASK:RelationExtraction"], ["TASK:RC"],
     "The entity pair is given at test time: relation classification (RC), not end-to-end RE (INC3, INC4)."),
    ("ZAZAAYEN", "Re-TACRED", ["TASK:RelationExtraction"], ["TASK:RC", "TASK:RI"],
     "Same setting as TACRED (RC; RI through no_relation); the V6 code was migrated as RE."),
    ("4WI7VJBN", "T-REx", ["NB_TRIPLES:1E6"], ["NB_TRIPLES:1E7"],
     "About 11 million triples aligned with Wikipedia abstracts (Elsahar et al., 2018)."),
    ("KD9VJ3D5", "RELD", ["NB_REL_TYPE:1E4"], ["NB_REL_TYPE:1E3"],
     "1,034 relations according to the RELD documentation (~1,230 million triples: NB_TRIPLES 1E9 kept)."),
    # DERIVED_FROM (dataset lineage, for the family trees; datasets only, not knowledge bases)
    ("4ZTC677B", "TACRED", ["DERIVED_FROM:?"], ["DERIVED_FROM:TACKBP"],
     "Built on the corpus and queries of the TAC KBP slot-filling challenges."),
    ("A5YJ5WPQ", "TACREV", [], ["DERIVED_FROM:TACRED"], "Re-annotation of the TACRED dev and test sets."),
    ("ZAZAAYEN", "Re-TACRED", [], ["DERIVED_FROM:TACRED"], "Re-annotation of TACRED."),
    ("T7JXWKC8", "Re-DocRED", [], ["DERIVED_FROM:DocRED"], "Re-annotation of DocRED (false negatives)."),
    ("SE89IIXL", "FewRel 2.0", ["DERIVED_FROM:?"], ["DERIVED_FROM:FewRel"],
     "Extends FewRel with a biomedical test domain and none-of-the-above relations."),
    ("KVNCQTXA", "NYT-Multi", ["DERIVED_FROM:?"], ["DERIVED_FROM:NYT10"],
     "Re-split of the NYT corpus of Riedel et al. (2010) for overlapping triples."),
    ("K38KHIQ8", "NYT11-HRL", ["DERIVED_FROM:?"], ["DERIVED_FROM:NYT10", "DERIVED_FROM:NYT11"],
     "Uses NYT10 and NYT11 (Hoffmann et al., 2011)."),
    ("K4674E8Z", "SciERC", ["DERIVED_FROM:?"], ["DERIVED_FROM:SemEval2017Task10", "DERIVED_FROM:SemEval2018Task7"],
     "Extends SemEval 2017 Task 10 and SemEval 2018 Task 7 (Luan et al., 2018)."),
    ("LEXA584T", "BiodiViz", ["DERIVED_FROM:?"], ["DERIVED_FROM:BiodivNERE"],
     "Its NER and RE models are trained on the BiodivNERE corpora."),
    ("4M9HMLMX", "Japanese case reports", ["DERIVED_FROM:?"], ["DERIVED_FROM:MedTxtCR"],
     "Annotates the MedTxt-CR case report corpus (J-Stage)."),
    # TEXT_SOURCE / KB_SOURCE of the scientific datasets (new TEXT_SOURCE value ScholarlyPapers, 2026-11-19)
    ("K4674E8Z", "SciERC", ["TEXT_SOURCE:?", "TEXT_SOURCE:Other", "KB_SOURCE:?"],
     ["TEXT_SOURCE:ScholarlyPapers", "KB_SOURCE:None"],
     "Abstracts of AI conference papers; manual annotation, no knowledge base."),
    ("DX9YBYQX", "SemEval-2018 T7", ["TEXT_SOURCE:Other", "KB_SOURCE:MeSH", "KB_SOURCE:?"],
     ["TEXT_SOURCE:ScholarlyPapers", "KB_SOURCE:None"],
     "ACL Anthology abstracts; MeSH (medical vocabulary) was a coding error."),
    ("EX3TTA6L", "SciREX", ["TEXT_SOURCE:Other", "KB_SOURCE:?"], ["TEXT_SOURCE:ScholarlyPapers"],
     "Full texts of papers listed on Papers with Code; KB_SOURCE:None kept."),
    ("9KEDLAIQ", "PolyNERE", ["TEXT_SOURCE:Web"], ["TEXT_SOURCE:ScholarlyPapers"],
     "Abstracts of polymer-science papers."),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--review", type=Path, default=REVIEW)
    a = ap.parse_args()
    src = {l.split(":", 1)[0].strip(): l.split(":", 1)[1].strip().strip("'\"")
           for l in (a.review / "zotero_source.yml").read_text(encoding="utf-8").splitlines() if ":" in l}
    keys = (Path.home() / ".config" / "scilex" / "keys.yml").read_text(encoding="utf-8")
    api_key = re.search(r"Zotero:\s*\n(?:\s+\w+:.*\n)*?\s+api_key:\s*(\S+)", keys).group(1)
    base = f"https://api.zotero.org/groups/{src['library_id']}"
    headers = {"Zotero-API-Key": api_key, "Zotero-API-Version": "3"}
    print(f"library: groups/{src['library_id']}")
    for key, label, remove, add, reason in CORRECTIONS:
        with urllib.request.urlopen(urllib.request.Request(f"{base}/items/{key}", headers=headers), timeout=60) as r:
            item = json.load(r)
        current = [t["tag"] for t in item["data"].get("tags", [])]
        gone = [t for t in remove if t in current]
        new = [t for t in add if t not in current]
        print(f"\n{label} ({key}, version {item['version']}): {reason}")
        print(f"  remove {gone or 'nothing'}; add {new or 'nothing'}")
        missing = [t for t in remove if t not in current]
        if missing:
            print(f"  note: not present (already corrected?): {missing}")
        if not a.apply or not (gone or new):
            continue
        tags = [t for t in current if t not in gone] + new
        body = json.dumps({"tags": [{"tag": t} for t in tags]}).encode()
        req = urllib.request.Request(f"{base}/items/{key}", data=body, method="PATCH",
                                     headers={**headers, "Content-Type": "application/json",
                                              "If-Unmodified-Since-Version": str(item["version"])})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"  written (HTTP {r.status}, new version {r.headers.get('Last-Modified-Version')})")
        except urllib.error.HTTPError as e:
            print(f"  FAILED: HTTP {e.code} {e.read().decode()[:200]}")
    if not a.apply:
        print("\nDry run: nothing written. Re-run with --apply to write.")


if __name__ == "__main__":
    main()
