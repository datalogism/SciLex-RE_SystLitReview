"""Clean the consolidated benchmark results before any saturation analysis (Section 7.3).

    python -I 01_clean_benchmarks.py      # standard library only

Input : data/Benchmark_consolidated.csv, the third-party results consolidated for the first version
        (PapersWithCode, Nayak et al. 2021, Ye et al. 2022), kept unchanged.
Output: outputs/benchmark_clean.csv   one row per (evaluation configuration, model), with status
        outputs/cleaning_log.csv      every change made to a raw row, with its reason
        outputs/configurations.csv    configurations: dataset, version, setting, metric, matching, test size

An *evaluation configuration* is (dataset, version, setting, metric, matching criterion): scores are
only compared within a configuration. The raw file mixes them (exact and partial matching on WebNLG,
three NYT versions under one name, end-to-end and given-entity DocRED, ...).

Every correction below is checked against the papers' own tables, as extracted in
SciLex-LmmAnnotator/experiments/results_extraction (LLM labels, scores read from the LaTeX/PDF cells),
or flagged `unverified` when the paper is not in the review's collection.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "Benchmark_consolidated.csv"
OUT = HERE / "outputs"

# --- evaluation configurations -------------------------------------------------------------------
# n_test / unit: size of the test set in the unit scored by F1 (to check against the dataset papers
# before computing standard errors; `?` = not checked yet).
CONFIGS = {
    "NYT24-exact": dict(dataset="NYT", version="Zeng et al. 2018 (NYT24, NYT-Multi in Table 9)", setting="supervised",
                        metric="micro-F1 on triples", matching="exact entity boundaries", n_test=8616, unit="triples (5,000 sentences; PRGC Table 2)"),
    "NYT24-partial": dict(dataset="NYT", version="Zeng et al. 2018 (NYT*, last word of entities)", setting="supervised",
                          metric="micro-F1 on triples", matching="partial (last token)", n_test=8110, unit="triples (5,000 sentences; PRGC Table 2)"),
    "NYT29": dict(dataset="NYT", version="Takanobu et al. 2019 (NYT10-HRL, NYT29)", setting="supervised",
                  metric="micro-F1 on triples", matching="exact", n_test=5859, unit="triples (4,006 sentences; Nayak & Ng 2020 Table 2)"),
    "NYT11-HRL": dict(dataset="NYT", version="Takanobu et al. 2019 (NYT11-HRL)", setting="supervised",
                      metric="micro-F1 on triples", matching="exact", n_test=370, unit="triples (369 sentences; Takanobu et al. 2019 Table 1)"),
    "WebNLG-exact": dict(dataset="WebNLG", version="Zeng et al. 2018 RE split", setting="supervised",
                         metric="micro-F1 on triples", matching="exact entity boundaries", n_test=1607, unit="triples (703 sentences; PRGC Table 2)"),
    "WebNLG-partial": dict(dataset="WebNLG", version="Zeng et al. 2018 RE split (WebNLG*)", setting="supervised",
                           metric="micro-F1 on triples", matching="partial (last token)", n_test=1591, unit="triples (703 sentences; PRGC Table 2)"),
    "TACRED": dict(dataset="TACRED", version="original (Zhang et al. 2017)", setting="supervised",
                   metric="micro-F1 excluding no_relation", matching="given entities", n_test=3325, unit="positive test instances (15,509 minus 12,184 negatives; TACREV Table 1)"),
    "Re-TACRED": dict(dataset="TACRED", version="Re-TACRED (Stoica et al. 2021)", setting="supervised",
                      metric="micro-F1 excluding no_relation", matching="given entities", n_test=None, unit="?"),
    "SemEval2010T8": dict(dataset="SemEval-2010 Task 8", version="official", setting="supervised",
                          metric="official macro-F1 (9 relations, direction, excluding Other)", matching="given entities",
                          n_test=2717, unit="test instances"),
    "DocRED": dict(dataset="DocRED", version="original (Yao et al. 2019)", setting="human-annotated training data only",
                   metric="F1 on test (leaderboard)", matching="given entities", n_test=12101, unit="facts (1,000 documents; DocRED Table 3)"),
    "DocRED-DS": dict(dataset="DocRED", version="original", setting="with distantly supervised training data",
                      metric="F1 on test (leaderboard)", matching="given entities", n_test=None, unit="facts (test labels hidden)"),
    "DocRED-e2e": dict(dataset="DocRED", version="original", setting="end-to-end (entities predicted)",
                       metric="micro-F1, strict", matching="exact mentions", n_test=None, unit="facts"),
}

# raw (dataset, metric) -> default configuration; rows whose dataset is not listed keep "<dataset> | <metric>"
DEFAULT = {("TACRED", "F1"): "TACRED", ("SemEval-2010 Task 8", "F1"): "SemEval2010T8",
           ("Re-TACRED", "F1"): "Re-TACRED", ("WebNLG", "F1"): "WebNLG-exact", ("WebNLG", "F1_Partial"): "WebNLG-partial",
           ("DocRED", "F1"): "DocRED", ("DocRED", "Ign F1"): "DocRED", ("DocRED", "Relation F1"): "DocRED"}

ALIAS = {"DEEPSTRUCT": "DeepStruct", "PNDEC": "PNDec", "CopyRE": "CopyR", "MrMeep": "MrMep", "CopyMLT": "CopyMTL",
         "SPTRee": "SPTree", "ETLSPAN": "ETLSpan", "SPANBERT": "SpanBERT", "CGTBERT": "CGT", "CGT": "CGT",
         "SPNBERT": "SPN", "CGCN": "C-GCN"}

# Row rules, keyed by (raw dataset, raw model, raw source). Fields: config, score, status, note.
# status: corrected (value or configuration changed, evidence given), dropped, unverified (kept, to check)
P = "paper table (results_extraction)"
V = "paper, checked 2026-11-19"
RULES = {
    # NYT: the rows labelled NYT10-HRL are almost all the NYT of Zeng et al. (2018), NYT24 in Nayak's survey
    ("NYT10-HRL", "Tagging", "Nayak_2021"): dict(config="NYT24-partial", note="NovelTagging, partial match column of Nayak 2021"),
    ("NYT10-HRL", "CopyRE", "ye-etal-2022-generative"): dict(config="NYT24-partial", note="CopyRE on Zeng's NYT (last-word entities)"),
    ("NYT10-HRL", "CopyR", "Nayak_2021"): dict(status="dropped", note="duplicate of CopyRE (same score, other survey)"),
    ("NYT10-HRL", "CopyRRL", "ye-etal-2022-generative"): dict(config="NYT24-partial", note=f"OrderCopyRE on NYT* ({P})"),
    ("NYT10-HRL", "GraphR", "Nayak_2021"): dict(config="NYT24-partial", note=f"GraphRel 2p, partial match ({P})"),
    ("NYT10-HRL", "MrMep", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24, exact entity matching ({P})"),
    ("NYT10-HRL", "HRL", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24 ({P})"),
    ("NYT10-HRL", "TPLinkerBERT", "PWC"): dict(config="NYT24-exact", note=f"NYT24 exact ({P}); NYT* = 91.9"),
    ("NYT10-HRL", "CopyMTL", "ye-etal-2022-generative"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "CopyMTL", "Nayak_2021"): dict(status="dropped", note="duplicate of CopyMTL (Ye et al. 2022)"),
    ("NYT10-HRL", "PNDEC", "ye-etal-2022-generative"): dict(status="dropped", config="NYT24-exact",
                                                            note=f"83.8 is the ensemble of PNDec ({P}); the single model (78.9) is kept"),
    ("NYT10-HRL", "PNDec", "Nayak_2021"): dict(config="NYT24-exact", note=f"single model ({P})"),
    ("NYT10-HRL", "SPN", "ye-etal-2022-generative"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "Seq2UMTree", "ye-etal-2022-generative"): dict(config="NYT24-exact",
                                                                 note=f"F1 .771 on the CopyRE split, entity begin and end decoded (Table 1; {V})"),
    ("NYT10-HRL", "ETLSpan", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "WDec", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "CasRelLSTM", "Nayak_2021"): dict(config="NYT24-partial", note=f"partial match column ({P})"),
    ("NYT10-HRL", "TPLinkerLSTM", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "RSAN", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "RIN", "Nayak_2021"): dict(config="NYT24-exact", note=f"NYT24 exact ({P})"),
    ("NYT10-HRL", "ReRe", "PWC"): dict(config="NYT29", note=f"ReRe on NYT10-HRL ({P}); PwC range 64.4-73.95, max kept"),
    ("NYT10-HRL", "CGT", "ye-etal-2022-generative"): dict(config="NYT24-exact", note=f"CGT BERT, NYT24 exact ({P})"),
    ("NYT10-HRL", "REBEL", "ye-etal-2022-generative"): dict(config="NYT24-exact", note=f"strict evaluation ({P})"),
    ("NYT10-HRL", "TANL", "ye-etal-2022-generative"): dict(config="NYT24-exact", note=f"strict evaluation ({P})"),
    ("NYT10-HRL", "UIE", "ye-etal-2022-generative"): dict(config="NYT24-exact", score=93.5,
                                                          note=f"Min 93.5 > Max 91.8 in the raw file; UIE reports 93.5 ({P})"),
    ("NYT10-HRL", "DEEPSTRUCT", "ye-etal-2022-generative"): dict(config="NYT24-exact", score=93.7,
                                                                 note=f"93.9 is not in the paper; relation F1 93.7 multi-task, 93.3 fine-tuned, TANL scripts (Table 2; {V})"),
    # rows labelled NYT11-HRL: Nayak's values are NYT29 (= NYT10-HRL), two PwC values are Zeng's NYT
    ("NYT11-HRL", "SPTRee", "Nayak_2021"): dict(config="NYT29", note=f"NYT29 ({P})"),
    ("NYT11-HRL", "Tagging", "Nayak_2021"): dict(config="NYT29", score=46.4, note=f"Nayak et al. 2021 Table 8: NYT29 F1 0.464, exact matching ({V})"),
    ("NYT11-HRL", "CopyR", "Nayak_2021"): dict(config="NYT29", note=f"NYT29 ({P})"),
    ("NYT11-HRL", "HRL", "Nayak_2021"): dict(config="NYT29", note=f"NYT29 ({P})"),
    ("NYT11-HRL", "MrMeep", "Nayak_2021"): dict(config="NYT29", note=f"NYT29 ({P})"),
    ("NYT11-HRL", "PNDec", "Nayak_2021"): dict(config="NYT29", note=f"NYT29 ({P})"),
    ("NYT11-HRL", "WDec", "Nayak_2021"): dict(config="NYT29", note=f"NYT29 ({P})"),
    ("NYT11-HRL", "CasRelBERT", "PWC"): dict(config="NYT24-partial", note=f"CasRel BERT on NYT* ({P})"),
    ("NYT11-HRL", "TPLinkerLSTM", "PWC"): dict(status="dropped", config="NYT24-exact",
                                               note="same score as TPLinker LSTM on NYT24 exact, already kept"),
    ("NYT11-HRL", "ReRe", "PWC"): dict(config="NYT11-HRL", note=f"ReRe on NYT11-HRL ({P}); PwC range 53.8-56.23, max kept"),
    # WebNLG: the high scores are partial matching (WebNLG*)
    ("WebNLG", "TPLinkerBERT", "PWC"): dict(config="WebNLG-partial", note=f"91.9 is WebNLG* ({P}); exact = 88.4"),
    ("WebNLG", "TDEER", "PWC"): dict(config="WebNLG-partial", note=f"TDEER-BERT 93.1, compared with the WebNLG* scores of CasRel and TPLinker (Table 2; {V})"),
    ("WebNLG", "PFN", "PWC"): dict(config="WebNLG-partial", note=f"partial match ({P}); stray value 78.7 in an extra column ignored"),
    ("WebNLG", "CasRelLSTM", "Nayak_2021"): dict(config="WebNLG-partial", score=83.7,
                                                 note=f"91.8 is CasRel BERT's score copied on the LSTM row; CasRel LSTM = 83.7 on WebNLG* ({P})"),
    ("WebNLG", "CGTBERT", "Nayak_2021"): dict(config="WebNLG-exact", score=83.4, note=f"CGT BERT exact = 83.4 ({P}); 83.7 was CasRel LSTM's"),
    # TACRED family
    ("TACRED", "AGGCN", "PWC"): dict(status="dropped", note=f"AGGCN reports 65.1 and C-AGGCN 69.0 ({P}); 68.2 matches no row"),
    ("Re-TACRED", "REBEL", "PWC"): dict(score=90.4, note=f"REBEL reports 90.4 on Re-TACRED ({P}); 94.0 matches no row"),
    # SemEval-2010 Task 8
    ("SemEval-2010 Task 8", "KnowPrompt", "PWC"): dict(score=90.2, note=f"93.0 is in no version of the paper; standard supervised F1 = 90.2 (Table 3; {V})"),
    # DocRED: PwC Min/Max span several leaderboard rows (Ign F1 and F1, with or without distant data)
    ("DocRED", "JEREX", "PWC"): dict(config="DocRED-e2e", score=40.4, note=f"end-to-end setting; JEREX = 40.4 ({P}); 64 matches no row"),
    ("DocRED", "REBEL", "PWC"): dict(config="DocRED-e2e", score=47.1, note=f"end-to-end setting; REBEL (pre-trained) = 47.1 ({P})"),
    ("DocRED", "DREEAM", "PWC"): dict(config="DocRED-DS", note=f"67.53 uses distantly supervised data ({P})"),
    ("DocRED", "SSAN", "PWC"): dict(config="DocRED-DS", score=65.92,
                                    note=f"63.78 is SSAN+adaptation Ign F1 with distant data; its F1 is 65.92 ({P})"),
    ("DocRED", "MIUK", "PWC"): dict(score=59.99, note=f"65.92 is not in the paper; test Ign F1 58.05 / F1 59.99 (Table 2; {V})"),
    ("DocRED", "LogiRE", "PWC"): dict(score=61.45, note=f"66.1 is not in the paper; best test F1 61.45 (ATLOP+LogiRE; 58.62 is GAIN+LogiRE Ign F1) (Table 3; {V})"),
    ("DocRED", "MRN", "PWC"): dict(score=61.74, note=f"62.05 is not in the paper; test F1 61.74 with BERT (56.19 is the GloVe Ign F1) (Table 2; {V})"),
    ("DocRED", "DocRED", "PWC"): dict(score=51.06, note=f"56.40 is not in the paper; best supervised baseline test F1 51.06 (BiLSTM) (Table 4; {V})"),
}


def num(x: str) -> float | None:
    x = (x or "").strip().replace(",", ".")
    try:
        return float(x)
    except ValueError:
        return None


def main() -> None:
    OUT.mkdir(exist_ok=True)
    raw = list(csv.reader(RAW.open(encoding="utf-8")))
    header, rows = raw[0][:9], raw[1:]
    clean, log, used = [], [], set()
    for i, r in enumerate(rows, start=2):
        rec = dict(zip(header, r[:9]))
        ds, met, model, src = rec["dataset"], rec["metric"], rec["model"], rec["Source"]
        lo, hi = num(rec["Min"]), num(rec["Max"])
        extra = [x for x in r[9:] if x.strip()]
        if extra:
            log.append(dict(line=i, dataset=ds, model=model, change="extra columns ignored", detail=" | ".join(extra)))
        rule = RULES.get((ds, model, src), {})
        if rule:
            used.add((ds, model, src))
        config = rule.get("config") or DEFAULT.get((ds, met.strip())) or f"{ds} | {met.strip()}"
        score = rule.get("score", hi)
        change = []
        if config != (DEFAULT.get((ds, met.strip())) or f"{ds} | {met.strip()}"):
            change.append(f"configuration -> {config}")
        if score != hi:
            change.append(f"score {hi} -> {score}")
        status = rule.get("status") or ("corrected" if change else "verified" if rule else "kept")
        if config not in CONFIGS and status == "kept":
            status = "not assessed"  # dataset/metric outside the configurations analysed
        name = ALIAS.get(model, model)
        if rule:
            if status in ("dropped", "unverified"):
                change.append(status)
            log.append(dict(line=i, dataset=ds, model=model, change="; ".join(change) or "checked", detail=rule["note"]))
        if name != model:
            log.append(dict(line=i, dataset=ds, model=model, change=f"model name -> {name}", detail="alias"))
        if lo is not None and hi is not None and lo != hi and "score" not in rule:
            log.append(dict(line=i, dataset=ds, model=model, change="range", detail=f"Min {lo} / Max {hi}: Max kept"))
        clean.append(dict(config=config, model=name, year=rec["year"], score=score, raw_dataset=ds, raw_metric=met.strip(),
                          raw_min=lo, raw_max=hi, source=src, status=status, note=rule.get("note", ""), line=i))
    missing = set(RULES) - used
    assert not missing, f"rules matching no raw row: {missing}"
    # exact duplicates within a configuration (same model, same score): keep the first
    seen = {}
    for c in clean:
        if c["status"] == "dropped":
            continue
        k = (c["config"], c["model"])
        if k in seen and seen[k]["score"] == c["score"]:
            c["status"] = "dropped"
            c["note"] = (c["note"] + "; " if c["note"] else "") + f"duplicate of line {seen[k]['line']}"
            log.append(dict(line=c["line"], dataset=c["raw_dataset"], model=c["model"], change="dropped", detail=c["note"]))
        elif k in seen:
            raise SystemExit(f"conflicting scores for {k}: lines {seen[k]['line']} and {c['line']}")
        else:
            seen[k] = c

    cols = ["config", "model", "year", "score", "status", "source", "raw_dataset", "raw_metric", "raw_min", "raw_max", "note", "line"]
    with (OUT / "benchmark_clean.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(sorted(clean, key=lambda c: (c["config"], -(c["score"] or 0))))
    with (OUT / "cleaning_log.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["line", "dataset", "model", "change", "detail"])
        w.writeheader()
        w.writerows(sorted(log, key=lambda d: d["line"]))
    with (OUT / "configurations.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["config", "dataset", "version", "setting", "metric", "matching", "n_test", "unit"])
        w.writeheader()
        for k, v in CONFIGS.items():
            w.writerow({"config": k, **v})

    by = defaultdict(list)
    for c in clean:
        if c["config"] in CONFIGS and c["status"] != "dropped":
            by[c["config"]].append(c)
    print(f"{len(rows)} raw rows -> {sum(c['status'] != 'dropped' for c in clean)} kept "
          f"({sum(c['status'] == 'dropped' for c in clean)} dropped), {len(log)} log entries")
    print(f"{'configuration':16} {'m':>3} {'unverif.':>8}  top-5 scores")
    for k in CONFIGS:
        cs = sorted(by[k], key=lambda c: -c["score"])
        top = ", ".join(f"{c['model']} {c['score']:g}{'?' if c['status'] == 'unverified' else ''}" for c in cs[:5])
        print(f"{k:16} {len(cs):>3} {sum(c['status'] == 'unverified' for c in cs):>8}  {top}")


if __name__ == "__main__":
    main()
