"""Effect of the publication window on the survey corpus (reviewer comment MET3).

Reports, for the 2026-11-18 release:
- surveys per publication year (does the corpus include surveys published after 2024?);
- the coverage period of the surveys (COVERAGE_START / COVERAGE_END codes, when coded);
- for the dataset and benchmark papers published since 2023 whose dataset name is coded
  (DATASET_CREATED), whether a survey of the corpus mentions that dataset (DATASET_EVAL /
  DATASET_TRAIN / DATASET codes of the surveys): an indication of the lag between the release
  of a dataset and its coverage by surveys. Indicative only: dataset names and coverage periods
  are not coded for every paper.

Output: outputs/window_bias.csv (stdlib only)
"""

from __future__ import annotations

import re
from collections import Counter

from common import live_corpus, read_csv, use_release, write_csv

RECENT = 2023
NO_VALUE = {"?", "nsp", "na", ""}


def year(date: str):
    m = re.search(r"(19|20)\d\d", date or "")
    return int(m.group(0)) if m else None


def main() -> None:
    if use_release():
        meta = {r["zotero_key"]: r for r in read_csv("release_metadata.csv")}
        tags = {r["zotero_key"]: [t for t in r["tags"].split(";") if ":" in t] for r in read_csv("release_tags.csv")}
    else:
        meta = {r["zotero_key"]: r for r in live_corpus()}
        tags = {k: [t for t in r["tags"].split(";") if ":" in t] for k, r in meta.items()}
    values = lambda k, dim: [t.split(":", 1)[1] for t in tags.get(k, []) if t.split(":", 1)[0] == dim
                             and t.split(":", 1)[1].strip().casefold() not in NO_VALUE]

    surveys = [k for k, r in meta.items() if "/ Review or State of the art" in r["zotero_collections"]]
    data_papers = [k for k, r in meta.items() if "/ Dataset" in r["zotero_collections"] or "/ Benchmark" in r["zotero_collections"]]
    by_year = Counter(year(meta[k]["date"]) for k in surveys)
    rows = [{"measure": f"surveys published in {y}", "value": n} for y, n in sorted(by_year.items(), key=lambda kv: str(kv[0]))]
    rows.append({"measure": "surveys published since 2024", "value": sum(n for y, n in by_year.items() if y and y >= 2024)})
    rows.append({"measure": "surveys published after 2024", "value": sum(n for y, n in by_year.items() if y and y > 2024)})

    ends = [int(v) for k in surveys for v in values(k, "COVERAGE_END") if v.isdigit()]
    rows.append({"measure": "surveys with a coded coverage end", "value": len(ends)})
    rows.append({"measure": "latest coverage end", "value": max(ends) if ends else ""})

    mentioned = Counter()
    for k in surveys:
        for dim in ("DATASET_EVAL", "DATASET_TRAIN", "DATASET"):
            mentioned.update(v.casefold() for v in values(k, dim))
    recent = [k for k in data_papers if (year(meta[k]["date"]) or 0) >= RECENT]
    named = [k for k in recent if values(k, "DATASET_CREATED")]
    covered = [k for k in named if any(v.casefold() in mentioned for v in values(k, "DATASET_CREATED"))]
    rows += [{"measure": f"dataset/benchmark papers published since {RECENT}", "value": len(recent)},
             {"measure": "  of which with a coded dataset name", "value": len(named)},
             {"measure": "  of which mentioned by a survey of the corpus", "value": len(covered)},
             {"measure": "  covered datasets", "value": "; ".join(sorted({v for k in covered for v in values(k, "DATASET_CREATED") if v.casefold() in mentioned}))}]
    write_csv("window_bias.csv", rows)
    for r in rows:
        print(f"{r['measure']:55} {r['value']}")


if __name__ == "__main__":
    main()
