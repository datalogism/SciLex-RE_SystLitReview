"""Which V7 codes are missing in the current SciLEx review (Survey2026), per paper and per dimension.

    <SciLEx venv>/python 05_missing_codes.py

For every paper of the review, by contribution type (its Zotero collections), and every V7 dimension
that applies to that type (grid_v7.csv; benchmarks: dataset + model dimensions), the cell is:
  coded        an expert value (incl. NA / 0 / None)
  not stated   NSP
  proposal     only a model proposal (TAG-AUTO:value), not yet validated
  to fill      only the '?' placeholder
  missing      no tag at all
Screening dimensions (SCREEN, EXCLUSION, INCLUSION_EXCEPTION) are left out.
Writes outputs/missing_codes_by_paper.csv, missing_codes_by_dimension.csv and prints a summary.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
from scilex.gui.services.extend import read_results  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS = Path(r"C:\Users\doccr\SciLEx\Survey2026\output\Survey2026\aggregated_results.csv")
GRID = HERE.parent / "annotation_metrics" / "data" / "grid_v7.csv"
OUT = HERE / "outputs"
TYPES = {"Dataset": "datasets", "Model or Method": "models", "Review or State of the art": "surveys", "Benchmark": "benchmarks"}
SKIP = {"SCREEN", "EXCLUSION", "INCLUSION_EXCEPTION"}
STATUSES = ["coded", "not stated", "proposal", "to fill", "missing"]


def main() -> None:
    grid = list(csv.DictReader(GRID.open(encoding="utf-8")))
    applies = defaultdict(list)
    for g in grid:
        if g["tag"] in SKIP:
            continue
        for t in ("datasets", "surveys", "models"):
            if g[t].strip():
                applies[t].append(g["tag"])
        if g["datasets"].strip() or g["models"].strip():
            applies["benchmarks"].append(g["tag"])
    d = read_results(RESULTS)
    by_paper, by_dim = [], defaultdict(Counter)
    for _, r in d.iterrows():
        cols = [c.strip() for c in str(r.get("zotero_collections", "")).split(";")]
        types = [TYPES[c] for c in cols if c in TYPES]
        if not types:
            continue
        tags = defaultdict(set)
        for t in str(r["tags"]).split(";"):
            dim, sep, val = t.partition(":")
            if sep and val.strip():
                tags[dim.strip().upper()].add(val.strip())
        dims = sorted({x for t in types for x in applies[t]})
        st = {}
        for dim in dims:
            vals = tags.get(dim, set())
            real = {v for v in vals if v != "?" and v.upper() != "NSP"}
            if real:
                st[dim] = "coded"
            elif any(v.upper() == "NSP" for v in vals):
                st[dim] = "not stated"
            elif tags.get(dim + "-AUTO"):
                st[dim] = "proposal"
            elif "?" in vals:
                st[dim] = "to fill"
            else:
                st[dim] = "missing"
            for t in types:
                by_dim[(t, dim)][st[dim]] += 1
        c = Counter(st.values())
        done = c["coded"] + c["not stated"]
        by_paper.append({"key": r["zotero_key"], "label": r.get("shortTitle") or str(r["title"])[:40],
                         "year": str(r.get("date", ""))[:4], "types": "+".join(types), "dimensions": len(dims),
                         **{s: c[s] for s in STATUSES}, "complete_pct": round(100 * done / len(dims)) if dims else 0,
                         "missing_dims": "|".join(k for k, v in st.items() if v in ("missing", "to fill", "proposal")),
                         "title": r["title"]})
    OUT.mkdir(exist_ok=True)
    by_paper.sort(key=lambda p: (p["complete_pct"], p["types"]))
    with (OUT / "missing_codes_by_paper.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(by_paper[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(by_paper)
    rows = []
    for (t, dim), c in sorted(by_dim.items()):
        n = sum(c.values())
        rows.append({"type": t, "dimension": dim, "papers": n, **{s: c[s] for s in STATUSES},
                     "complete_pct": round(100 * (c["coded"] + c["not stated"]) / n)})
    with (OUT / "missing_codes_by_dimension.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # summary
    print("papers per type and completeness (coded + not stated / applicable cells):")
    for t in ("datasets", "models", "benchmarks", "surveys"):
        ps = [p for p in by_paper if t in p["types"].split("+")]
        cells = Counter()
        for p in ps:
            for s in STATUSES:
                cells[s] += p[s]
        n = sum(cells.values())
        bands = Counter("0-24%" if p["complete_pct"] < 25 else "25-74%" if p["complete_pct"] < 75 else "75-100%" for p in ps)
        print(f"  {t:10s} {len(ps):3d} papers | cells {n}: " + ", ".join(f"{s} {cells[s]} ({100*cells[s]/n:.0f}%)" for s in STATUSES)
              + f" | papers by completeness {dict(bands)}")
    print("\nleast complete papers:")
    for p in by_paper[:25]:
        print(f"  {p['complete_pct']:3d}%  {p['types']:22s} {p['year']}  {p['label'][:40]:40s} missing {p['missing']}, to fill {p['to fill']}, proposal {p['proposal']}")
    print("\nleast complete dimensions for dataset papers:")
    for r in sorted([r for r in rows if r["type"] == "datasets"], key=lambda r: r["complete_pct"])[:20]:
        print(f"  {r['complete_pct']:3d}%  {r['dimension']:24s} missing {r['missing']}, to fill {r['to fill']}, proposal {r['proposal']}")


if __name__ == "__main__":
    main()
