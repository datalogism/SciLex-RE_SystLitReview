"""Clean the system names of the extracted results before the consolidation (04_from_records.py).

    python -I 00_clean_records.py            # standard library only
    python -I 04_from_records.py --clean     # consolidation on the cleaned records

Input : data/results_records.jsonl          (not modified)
        papers.csv, model_papers.csv         authors of each paper; label of the model papers (model name, or first author):
                                             ../snapshot/... in the working copy, ../00_corpus and ../06_models in the repository
        data/system_row_names.csv            rows a person named in SciLEx (Consolidate step), exported from the review (optional)
        data/system_names_overrides.csv      paper_key,name,basis : names set by hand (optional)
Output: data/results_records_clean.jsonl    same fields, plus `system_raw` when the name was changed
        data/system_names.csv               one row per paper with a renamed system: the name used and its basis (to review)
        outputs/records_rejected.jsonl      records left out, with the reason
        outputs/clean_decisions.jsonl       the same changes as SciLEx decisions (corrected / rejected), see
                                            push_clean_decisions_to_scilex.py
        outputs/clean_log.txt               counts of every rule

Rules
C0. One record per id: the latest extraction replaces an older one (as SciLEx does).
C1. Exact duplicates (same paper, table, system, dataset, version, split, setting, metric, value) are kept once.
C2. A paper's own result ("proposed") whose system has no name -- empty, "Ours", "Our model", "Proposed", "Full model",
    or the title of the paper -- takes the name of the paper's model. A variant is kept: "Ours (mix-AAO)" becomes
    "<name> (mix-AAO)". The name is, in this order: the hand-set override; the label of the paper when it is a model
    name (it differs from the first author's surname); else "<Surname> et al. <year>".
C3. A result that is not the paper's own and whose system has no name (empty, "Baseline", "None", "Model") cannot be
    attributed to a system: it is left out. Named baselines ("Baseline-FORGE2020", "Baseline 1") are kept, and so are
    the rows a person named in SciLEx (C3b), under that name.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "outputs"


def first_existing(*paths: Path) -> Path:
    return next((p for p in paths if p.exists()), paths[0])


# working copy: ../snapshot ; published repository: ../00_corpus and ../06_models
PAPERS = first_existing(HERE.parent / "snapshot" / "data" / "papers.csv", HERE.parent / "00_corpus" / "papers.csv")
MODELS = first_existing(HERE.parent / "snapshot" / "outputs" / "model_papers.csv",
                        HERE.parent / "06_models" / "outputs" / "model_papers.csv")

OURS = re.compile(r"^[\s(\[]*(our\s+(full\s+)?(model|method|approach|system|framework)\b|ours?(?![a-z])|"
                  r"proposed\s+(model|method|approach)\b|proposed\b|this\s+(work|paper)\b|full\s+model\b)[\s*:†)\]]*", re.I)
NO_NAME = re.compile(r"^\W*(baseline|none|model|n/?a|\?+|-+)?\W*$", re.I)


def norm(x: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (x or "").lower())


def surname(authors: str) -> str:
    first = (authors or "").split(";")[0].strip()
    return first.split()[-1] if first else ""


def main() -> None:
    csv.field_size_limit(10 ** 9)
    recs = [json.loads(l) for l in (DATA / "results_records.jsonl").open(encoding="utf-8")]
    papers = {r["zotero_key"]: r for r in csv.DictReader(PAPERS.open(encoding="utf-8"))}
    label = {r["key"]: r["label"].strip() for r in csv.DictReader(MODELS.open(encoding="utf-8"))}
    info = {r["paper_key"]: r for r in csv.DictReader((DATA / "results_papers.csv").open(encoding="utf-8"))}
    over = {}
    if (DATA / "system_names_overrides.csv").exists():
        over = {r["paper_key"]: r for r in csv.DictReader((DATA / "system_names_overrides.csv").open(encoding="utf-8"))}

    def paper_name(key: str) -> tuple[str, str]:
        if key in over:
            return over[key]["name"], "set by hand: " + over[key]["basis"]
        sur = surname(papers.get(key, {}).get("authors", ""))
        lab = label.get(key, "")
        if lab and norm(lab) != norm(sur):
            return lab, "label of the paper in the review (model name)"
        year = info.get(key, {}).get("year", "")
        if sur:
            return f"{sur} et al. {year}", "no model name: first author and year"
        return f"{info.get(key, {}).get('title', key)[:40]} ({year})", "no model name, no author: title"

    row_names = {}                      # rows a person named in SciLEx (Consolidate step), exported from the review
    if (DATA / "system_row_names.csv").exists():
        row_names = {r["id"]: r["name_in_scilex"] for r in csv.DictReader((DATA / "system_row_names.csv").open(encoding="utf-8"))}
    log, rejected, clean = Counter(), [], []
    renamed = defaultdict(Counter)
    decisions = []                      # SciLEx decisions (annotations/results/decisions.jsonl format)
    latest = {r["id"]: r for r in recs}  # C0: one record per id, the latest extraction (as SciLEx does)
    log["C0 older versions of a record id dropped"] = len(recs) - len(latest)
    seen = set()
    for r in latest.values():
        dup = (r["paper_key"], r.get("table"), r["system"], r["dataset"], r["version"], r["split"], r["setting"], r["metric"], r["value"])
        if dup in seen:
            log["C1 exact duplicates dropped"] += 1
            rejected.append(dict(r, reason="C1 exact duplicate"))
            decisions.append(dict(id=r["id"], paper_key=r["paper_key"], outcome="rejected", fields={}, rule="C1 exact duplicate"))
            continue
        seen.add(dup)
        s = r["system"].strip()
        title = info.get(r["paper_key"], {}).get("title", "")
        is_title = len(norm(s)) >= 15 and norm(title).startswith(norm(s))
        ours = bool(s) and bool(OURS.match(s))   # "Ours" is the paper's own system, whatever the extracted flag says
        if ours or (r["proposed"] and (not s or is_title)):
            name, _ = paper_name(r["paper_key"])
            rest = "" if (not s or is_title) else OURS.sub("", s, count=1).strip()
            first = rest.split()[0] if rest.split() else ""
            if first and norm(first) and norm(name).endswith(norm(first)):   # "Our BERT Base" -> "BlueBERT Base"
                rest = rest[len(first):].strip()
            if norm(rest) in ("", norm(name)):                    # "Ours (DyGIE++)" -> "DyGIE++"
                new = name
            else:
                new = f"{name}{'' if rest[0] in '+-' and rest[1:2] != ' ' else ' '}{rest}"
            fields = {"system": new} if r["proposed"] else {"system": new, "proposed": True}
            if not r["proposed"]:
                log["C2 of which flagged as not the paper's own (flag corrected)"] += 1
            r = dict(r, system_raw=r["system"], system=new, proposed=True)
            kind = "empty" if not s else ("title of the paper" if is_title else "Ours-like")
            log[f"C2 own results renamed ({kind})"] += 1
            renamed[r["paper_key"]][f"{s or '(empty)'} -> {new}"] += 1
            decisions.append(dict(id=r["id"], paper_key=r["paper_key"], outcome="corrected", fields=fields,
                                  rule="C2 own result without a name"))
        elif not r["proposed"] and NO_NAME.match(s) and r["id"] in row_names:
            new = row_names[r["id"]]
            r = dict(r, system_raw=r["system"], system=new)
            log["C3b unnamed rows named by hand in SciLEx (Consolidate step)"] += 1
            decisions.append(dict(id=r["id"], paper_key=r["paper_key"], outcome="corrected", fields={"system": new},
                                  rule="C3b row named in SciLEx"))
        elif not r["proposed"] and NO_NAME.match(s):
            log[f"C3 unattributable results left out ({'empty' if not s else s.lower()})"] += 1
            rejected.append(dict(r, reason="C3 not the paper's own result and no system name"))
            decisions.append(dict(id=r["id"], paper_key=r["paper_key"], outcome="rejected", fields={},
                                  rule="C3 no system name"))
            continue
        clean.append(r)
    with (OUT / "clean_decisions.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for d in decisions:
            f.write(json.dumps(dict(d, reviewer="script:00_clean_records.py"), ensure_ascii=False) + "\n")

    with (DATA / "results_records_clean.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in clean:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (OUT / "records_rejected.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in rejected:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (DATA / "system_names.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["paper_key", "year", "title", "name_used", "basis", "n_records", "examples"])
        for key, c in sorted(renamed.items(), key=lambda kv: -sum(kv[1].values())):
            name, basis = paper_name(key)
            w.writerow([key, info[key]["year"], info[key]["title"], name, basis, sum(c.values()),
                        " | ".join(f"{k} ({n})" for k, n in c.most_common(4))])
    lines = [f"records in: {len(recs)} from {len({r['paper_key'] for r in recs})} papers"]
    lines += [f"{k}: {v}" for k, v in sorted(log.items())]
    lines += [f"records out: {len(clean)} from {len({r['paper_key'] for r in clean})} papers",
              f"papers with a renamed system: {len(renamed)}",
              f"papers left with no record: {len({r['paper_key'] for r in recs} - {r['paper_key'] for r in clean})}"]
    (OUT / "clean_log.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
