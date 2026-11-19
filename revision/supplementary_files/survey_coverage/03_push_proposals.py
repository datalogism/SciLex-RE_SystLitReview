"""Push the proposed survey codes (data/proposed_codes.json) to the review's Zotero group as
SciLEx proposals, i.e. DIMENSION-AUTO:value tags, to be accepted or corrected by the expert in
SciLEx's Validate queue. Existing tags are kept; nothing is removed.

    python 03_push_proposals.py            # dry run: show the tags that would be added
    python 03_push_proposals.py --apply    # write them to Zotero

Reads the group id from zotero_source.yml of the SciLEx review folder (Survey2026) and the API key
from ~/.config/scilex/keys.yml (never printed or stored). Each item is updated with the
If-Unmodified-Since-Version header, so a concurrent change makes the update fail instead of
overwriting it.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVIEW = Path(r"C:\Users\doccr\SciLEx\Survey2026")
DIMS = ["SURVEY_TYPE", "SURVEY_METHODOLOGY", "COVERAGE_START", "COVERAGE_END", "TASK",
        "SW_COVERAGE", "DATASET_MODEL_INTERACTION", "REPORTS"]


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
    print(f"library: groups/{src['library_id']} ({src.get('library_type', '?')})")
    headers = {"Zotero-API-Key": api_key, "Zotero-API-Version": "3"}

    proposals = json.loads((HERE / "data" / "proposed_codes.json").read_text(encoding="utf-8"))
    for key, codes in proposals.items():
        if key.startswith("_"):
            continue
        with urllib.request.urlopen(urllib.request.Request(f"{base}/items/{key}", headers=headers), timeout=60) as r:
            item = json.load(r)
        data = item["data"]
        current = [t["tag"] for t in data.get("tags", [])]
        wanted = [f"{dim}-AUTO:{v}" for dim in DIMS for v in codes.get(dim, [])]
        add = [t for t in wanted if t not in current]
        print(f"\n{key}  {data.get('title', '')[:70]}  (version {item['version']})")
        print("  already coded:", sorted(t for t in current if t.split(":")[0] in DIMS) or "none")
        print("  add:", add or "nothing")
        if not a.apply or not add:
            continue
        body = json.dumps({"tags": [{"tag": t} for t in current + add]}).encode()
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
