"""Freeze the SciLEx review Survey2026 into data/ (the inputs of Sections 5-7 of the revised article).

    <SciLEx venv>/python 00_freeze_snapshot.py

Writes data/papers.csv (one row per Zotero item: key, bibliographic fields, collections, tags),
data/result_records.jsonl (results extracted from the papers' tables by SciLEx, with the reviewer's
decision), data/grid_v7.csv (copy) and data/MANIFEST.json (time, sources, SHA-256 of each file).
Readers do not need to run this script: the frozen files are provided.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
from scilex.gui.services.extend import read_results  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
REVIEW = Path.home() / "SciLEx" / "Survey2026"
RESULTS = REVIEW / "output" / "Survey2026" / "aggregated_results.csv"
RECORDS = REVIEW / "output" / "Survey2026" / "annotations" / "results"
GRID = HERE.parent / "03_annotation" / "data" / "grid_v7.csv"
COLUMNS = ["zotero_key", "title", "shortTitle", "authors", "date", "DOI", "itemType", "journalAbbreviation",
           "conferenceName", "publisher", "zotero_collections", "tags", "crossref_cited_by", "github_repo", "pwc_url", "abstract"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    DATA.mkdir(exist_ok=True)
    d = read_results(RESULTS)
    d = d[d["zotero_key"].astype(str).str.fullmatch(r"[A-Z0-9]{8}")]
    # items discarded by a person (DELETED_BY:<ORCID>, e.g. duplicate Zotero items, 2026-11-24) are not papers of
    # the review; rule-based flags (DELETED_BY:filter:...) of kept papers are only warnings and stay
    discarded = d["tags"].fillna("").astype(str).apply(
        lambda t: any(x.strip().startswith("DELETED_BY:") and not x.strip().startswith("DELETED_BY:filter:")
                      for x in t.split(";")))
    n_discarded = int(discarded.sum())
    d = d[~discarded]
    cols = [c for c in COLUMNS if c in d.columns]
    with (HERE.parent / "00_corpus" / "papers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for _, r in d.iterrows():
            w.writerow(["" if str(r[c]) in ("nan", "NA", "None") else str(r[c]) for c in cols])
    decisions = {}
    for line in (RECORDS / "decisions.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            x = json.loads(line)
            decisions[x["id"]] = x  # last decision wins
    n = 0
    with (DATA / "result_records.jsonl").open("w", encoding="utf-8") as f:
        for line in (RECORDS / "records.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            dec = decisions.get(r["id"], {})
            r["decision"] = dec.get("outcome", "undecided")
            r.pop("from_zotero_note", None)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    shutil.copy2(GRID, DATA / "grid_v7.csv")
    files = {p.name: sha(p) for p in sorted(DATA.iterdir()) if p.name != "MANIFEST.json"}
    sync = json.loads((REVIEW / "zotero_sync_state.json").read_text(encoding="utf-8"))
    manifest = {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": {"review": "Survey2026", "zotero_group": "6768790",
                           "zotero_library_version": sync.get("library_version"),
                           "synced_at": sync.get("synced_at")},
                "papers": len(d), "discarded_items_left_out": n_discarded, "result_records": n, "files": files}
    (DATA / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
