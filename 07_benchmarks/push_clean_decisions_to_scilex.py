"""Write the decisions of 00_clean_records.py into the SciLEx review, then update the Zotero results notes.

    set SCILEX_REVIEW=<folder of the review>                            # the folder holding scilex.yml
    <SciLEx venv>/python push_clean_decisions_to_scilex.py             # dry run: what would change
    <SciLEx venv>/python push_clean_decisions_to_scilex.py --apply     # append the decisions to the SciLEx store (backup first)
    <SciLEx venv>/python push_clean_decisions_to_scilex.py --notes     # after --apply: back up, then rewrite the outdated Zotero notes

- Decisions: outputs/clean_decisions.jsonl (corrected: new system name; rejected: no system name / exact duplicate),
  appended to <review>/annotations/results/decisions.jsonl with reviewer "script:00_clean_records.py".
  A record a person already corrected or rejected in SciLEx is left as it is.
- Notes: SciLEx's own `results_records.write_notes` (child note tagged `scilex-results`, updated in place). The current
  content of every note to rewrite is saved first in outputs/zotero_notes_backup_<date>.json.
- Export: the decisions of the review are copied back to data/results_decisions.jsonl (used by the explorer).
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from scilex.gui.services import release, results_records as rr, workspace

HERE = Path(__file__).resolve().parent
REVIEW = Path(os.environ.get("SCILEX_REVIEW", ""))   # folder of the SciLEx review (the one holding scilex.yml)
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")


def main() -> None:
    if not (REVIEW / "scilex.yml").is_file():
        raise SystemExit("Set SCILEX_REVIEW to the folder of the SciLEx review (the one holding scilex.yml).")
    review = workspace.read_review(REVIEW)
    store = rr.store_dir(review)
    new = [json.loads(l) for l in (HERE / "outputs" / "clean_decisions.jsonl").open(encoding="utf-8")]
    known, previous = rr.records(review), rr.decisions(review)
    todo, skipped = [], Counter()
    for d in new:
        before = previous.get(d["id"]) or {}
        if d["id"] not in known:
            skipped["record not in SciLEx"] += 1
        elif before.get("outcome") == rr.REJECTED or (before.get("fields") or {}):
            if before.get("reviewer") == d["reviewer"] and before.get("outcome") == d["outcome"] and before.get("fields") == d["fields"]:
                skipped["already applied"] += 1
            else:
                skipped["already corrected or rejected by a person"] += 1
        else:
            todo.append(dict(id=d["id"], paper_key=known[d["id"]]["paper_key"], outcome=d["outcome"], fields=d["fields"],
                             reviewer=d["reviewer"], rule=d["rule"], at=datetime.now().isoformat(timespec="seconds")))
    print(f"decisions: {len(new)} from the cleaning; to append: {len(todo)} {dict(Counter(d['outcome'] for d in todo))}; skipped: {dict(skipped)}")

    if "--apply" in sys.argv and todo:
        shutil.copy2(store / rr.DECISIONS, store / f"{rr.DECISIONS}.before_clean_{STAMP}")
        with (store / rr.DECISIONS).open("a", encoding="utf-8", newline="\n") as f:
            for d in todo:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        print(f"appended to {store / rr.DECISIONS} (backup .before_clean_{STAMP})")

    if "--apply" in sys.argv or "--notes" in sys.argv:   # export the review's decisions for the explorer
        latest = rr.decisions(review)
        with (HERE / "data" / "results_decisions.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for d in latest.values():
                row = {k: d.get(k) for k in ("id", "paper_key", "outcome", "fields")}   # no personal identifier in the export
                if str(d.get("reviewer", "")).startswith("script:"):
                    row.update(reviewer=d["reviewer"], rule=d.get("rule", ""))
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"data/results_decisions.jsonl: {len(latest)} decisions {dict(Counter(d['outcome'] for d in latest.values()))}")

    papers, titles = rr.by_paper(review), release._titles(review)
    status = {k: rr.note_status(review, p, titles.get(k, k)) for k, p in papers.items()}
    print("notes:", dict(Counter(status.values())))
    outdated = {k: papers[k] for k, s in status.items() if s in ("outdated", "new")}
    stale = [k for k, s in status.items() if s == "none" and k in rr.notes_state(review)]
    print(f"notes to rewrite: {len(outdated)}; notes left as they are because no result is kept any more: {stale}")

    if "--notes" in sys.argv and outdated:
        from scilex.gui.services.zotero_sync import _api

        api, _ = _api(review)
        state, backup = rr.notes_state(review), {}
        for key in outdated:
            note_key = (state.get(key) or {}).get("note_key")
            response = api._get(f"/items/{note_key}") if note_key else None
            if response is not None:
                data = response.json().get("data") or {}
                backup[key] = dict(note_key=note_key, version=data.get("version"), note=data.get("note"))
        path = HERE / "outputs" / f"zotero_notes_backup_{STAMP}.json"
        path.write_text(json.dumps(backup, ensure_ascii=False), encoding="utf-8")
        shutil.copy2(store / rr.NOTES, store / f"{rr.NOTES}.before_clean_{STAMP}")
        print(f"backup of {len(backup)} notes: {path.name}")
        print("written:", rr.write_notes(review, outdated, titles, api=api))


if __name__ == "__main__":
    main()
