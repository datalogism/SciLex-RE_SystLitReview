"""Build evaluation configurations from the results extracted from the review's papers.

    python -I 04_from_records.py         # standard library only; then 02_saturation.py --input records

Input : data/results_records.jsonl   28,825 scores read from the LaTeX/PDF tables of 204 papers of the
                                     Survey2026 review (SciLEx results annotation, imported 2026-11-18;
                                     LLM labels, scores read from the cells, not yet validated by hand)
        data/results_papers.csv      year of each paper
        outputs/benchmark_clean.csv  the cleaned consolidated file (01), used as a check
Output: outputs/benchmark_records.csv     one row per (configuration, system), same columns as benchmark_clean.csv
        outputs/configurations_records.csv
        outputs/records_check.csv          extracted vs consolidated scores for the same system and configuration
        outputs/records_log.txt            counts at every filtering step

Rules (each one counted in records_log.txt):
1. Test scores only: records whose split is dev or validation are dropped (70% have no split: kept).
   A generic "F1" in a table that also reports entity F1 is ambiguous and dropped.
2. A record goes to a configuration when its dataset, version, metric and setting match the configuration's
   rules. Only the standard supervised setting is kept (an empty setting, or a backbone/matching label);
   few-shot ratios, low-resource, zero-shot, continual, robustness, subsets (EPO, intra/inter...) are not.
3. Ablations, oracles and upper bounds are dropped; human performance is kept aside.
4. One system per paper for the paper's own model ("proposed"): its best test score in the configuration.
5. A baseline copied in other papers' tables is kept once, with the value most papers report; it is dropped
   when the system is also a proposed system of the corpus (its own paper's score wins). A baseline is
   `unverified` unless the same score appears in at least two papers or in the verified consolidated file.
6. Year: the paper's year for a proposed system; for a baseline, the year of its own paper when that paper is in
   the corpus (whatever benchmark it reports on), else the year of the first paper reporting it.
"""

from __future__ import annotations

import csv
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "outputs"
# --clean: read the records cleaned by 00_clean_records.py and write to outputs/clean_run/ (comparison run)
CLEAN = "--clean" in sys.argv
RECORDS = DATA / ("results_records_clean.jsonl" if CLEAN else "results_records.jsonl")
WOUT = OUT / "clean_run" if CLEAN else OUT
WOUT.mkdir(exist_ok=True)


def norm(x: str) -> str:
    return re.sub(r"[\s\-_.()]", "", (x or "").lower())


F1 = r"^(micro|macro|rel(ation)?|re\+?|rel\+|strict|relationstrictmicro)?f1?(score)?(%|µ)?$"
ACC = r"^(avg|average)?acc(uracy)?(%)?$"
BACKBONE = r"(bert|roberta|spanbert|albert|scibert|biobert|pubmedbert|glove|xlnet|electra|deberta|t5|bart|flan)"
STD_SETTING = re.compile(
    rf"^$|^(overall|supervised|fullysupervised|full|test|standard|relation|100%|strictevaluation|strict|"
    rf"(partial|exact)(entity)?match(ing)?|{BACKBONE}(base|large|cased|uncased|xl|xxl)*)$")
PARTIAL = re.compile(r"partial|\*|lastword|lasttoken")
EXACT = re.compile(r"exact|strict")

# name: datasets (normalised), version test, metric regex, setting rule, matching rule, n_test, unit
CONFIGS = {
    "NYT24-exact": dict(ds={"nyt", "nyt24", "nytmulti", "nyt*"}, ver=r"^(nyt|nyt24|nytmulti|nyt\*|)$", met=F1, match="exact",
                        n=8616, unit="triples"),
    "NYT24-partial": dict(ds={"nyt", "nyt24", "nytmulti", "nyt*"}, ver=r"^(nyt|nyt24|nytmulti|nyt\*|)$", met=F1, match="partial",
                          n=8110, unit="triples"),
    "NYT24-unspecified": dict(ds={"nyt", "nyt24", "nytmulti"}, ver=r"^(nyt|nyt24|nytmulti|)$", met=F1, match="none",
                              n=8110, unit="triples (matching not stated)"),
    "NYT29": dict(ds={"nyt29", "nyt10hrl", "nyt", "nyt10"}, ver=r"^(nyt29|nyt10hrl)$|^$", met=F1, match="any", n=5859, unit="triples",
                  ds_only={"nyt29", "nyt10hrl"}),
    "NYT11-HRL": dict(ds={"nyt11hrl", "nyt11"}, ver=r".*", met=F1, match="any", n=370, unit="triples"),
    "NYT10-Riedel-AUC": dict(ds={"nyt10", "nyt", "nytfreebase", "nytfb"}, ver=r"^(nyt10|nyt|nytfb|nytfreebase|riedel.*|)$",
                             met=r"^(auc|aucpr|pr ?auc)$", match="any", n=None, unit="?", ds_or_ver={"nyt10", "nytfb", "nytfreebase"}),
    "WebNLG-exact": dict(ds={"webnlg"}, ver=r"^(webnlg|)$", met=F1, match="exact", n=1607, unit="triples"),
    "WebNLG-partial": dict(ds={"webnlg", "webnlg*"}, ver=r"^(webnlg|webnlg\*|)$", met=F1, match="partial", n=1591, unit="triples"),
    "WebNLG-unspecified": dict(ds={"webnlg"}, ver=r"^(webnlg|)$", met=F1, match="none", n=1591, unit="triples (matching not stated)"),
    "TACRED": dict(ds={"tacred"}, ver=r"^(tacred|tacredoriginal|)$", met=F1, match="any", n=3325, unit="positive instances"),
    "TACREV": dict(ds={"tacrev", "tacred", "tacredrevisit"}, ver=r"^(tacrev|tacredrevisit(ed)?|tacredrevised|tacrevrevised|)$|^tacrev", met=F1,
                   match="any", n=3325, unit="positive instances before relabelling (TACRED test; TACREV Table 1)",
                   ds_or_ver={"tacrev", "tacredrevisit", "tacredrevisited", "tacredrevised"}),
    "Re-TACRED": dict(ds={"retacred", "tacred"}, ver=r"^retacred$", met=F1, match="any", n=None, unit="?", ds_or_ver={"retacred"}),
    "SemEval2010T8": dict(ds={"semeval2010task8", "semeval2010", "semevalt8", "semeval"}, ver=r"^(semeval2010task8|semeval2010|semeval|)$",
                          met=F1, match="any", n=2717, unit="test instances"),
    "DocRED": dict(ds={"docred"}, ver=r"^(docred|)$", met=r"^f1$|^relf1$", match="any", n=12101, unit="facts"),
    "DocRED-DS": dict(ds=set(), ver=r"^$", met=r"^$", match="any", n=12101, unit="facts (filled by the paper check: trained with distant data)"),
    "DocRED-IgnF1": dict(ds={"docred"}, ver=r"^(docred|)$", met=r"^(ign|igf1|ignf1|rel?ignf1)", match="any", n=12101, unit="facts"),
    "Re-DocRED": dict(ds={"redocred"}, ver=r"^(redocred|)$", met=r"^f1$", match="any", n=17450, unit="triples (500 docs x 34.9; Tan et al. 2022 Table 5, derived)"),
    "FewRel-5w1s": dict(ds={"fewrel", "fewrel10"}, ver=r"^(fewrel|fewrel10|10|)$", met=ACC, match="any", shot=(5, 1), n=10000, unit="episodes (10,000 sampled per setting, CodaLab; one query each assumed)"),
    "FewRel-5w5s": dict(ds={"fewrel", "fewrel10"}, ver=r"^(fewrel|fewrel10|10|)$", met=ACC, match="any", shot=(5, 5), n=10000, unit="episodes (10,000 sampled per setting, CodaLab; one query each assumed)"),
    "FewRel-10w1s": dict(ds={"fewrel", "fewrel10"}, ver=r"^(fewrel|fewrel10|10|)$", met=ACC, match="any", shot=(10, 1), n=10000, unit="episodes (10,000 sampled per setting, CodaLab; one query each assumed)"),
    "FewRel-10w5s": dict(ds={"fewrel", "fewrel10"}, ver=r"^(fewrel|fewrel10|10|)$", met=ACC, match="any", shot=(10, 5), n=10000, unit="episodes (10,000 sampled per setting, CodaLab; one query each assumed)"),
    "ACE2005": dict(ds={"ace2005", "ace05"}, ver=r"^(ace2005|ace05|)$", met=F1 + r"|^relationf1$|^rel\+?f1$|^re\+?f1$", match="any",
                    n=1151, unit="relations (80 docs; Taille et al. 2020 Table 8)", rel_only=True),
    "SciERC": dict(ds={"scierc"}, ver=r"^(scierc|)$", met=F1, match="any", n=974, unit="relations (100 abstracts; Taille et al. 2021 Table 4)", rel_only=True),
    "CoNLL04": dict(ds={"conll04"}, ver=r"^(conll04|)$", met=F1, match="any", n=422, unit="relations (288 sentences; Taille et al. 2020 Table 7)", rel_only=True),
    "ADE": dict(ds={"ade"}, ver=r"^(ade|)$", met=F1, match="any", n=6821, unit="relations over the 10 folds (SpERT)", rel_only=True),
    "CDR": dict(ds={"cdr", "bc5cdr"}, ver=r"^(cdr|bc5cdr|)$", met=F1, match="any", n=1066, unit="CID relations (500 abstracts; Li et al. 2016 Table 2)"),
    "GDA": dict(ds={"gda"}, ver=r"^(gda|)$", met=F1, match="any", n=1502, unit="positive pairs (1,000 abstracts; EoG Table 8)"),
    "ChemProt": dict(ds={"chemprot"}, ver=r"^(chemprot|)$", met=F1, match="any", n=3458, unit="relations, 5 classes (BLUE Table 1)"),
    "DDI": dict(ds={"ddi", "ddi2013"}, ver=r"^(ddi|ddi2013|)$", met=F1, match="any", n=979, unit="relations (BLUE Table 1)"),
    "BioRED": dict(ds={"biored"}, ver=r"^(biored|)$", met=F1, match="any", n=1163, unit="relations (100 abstracts; Luo et al. 2022 Table 4)"),
    "DialogRE": dict(ds={"dialogre"}, ver=r"^(dialogre|dialogrev1|dialogrev2|v2|)$", met=F1, match="any", n=1526, unit="positive triples (357 dialogues; v1 test)"),
}
EXCLUDE_METRIC = re.compile(r"entity|ner|coref|prec|rec|^p$|^r$|speed|#|std|σ|time|param|loss|hits|mrr|auc")
EXCLUDE_SYSTEM = re.compile(r"w/o|without|−|^-|ablat|\bonly\b|^\+|random|oracle|upper ?bound|gold|majority|\(dev\)")
HUMAN = re.compile(r"human|annotator|people")
NEG_SETTING_FEWREL = re.compile(r"task|continual|decrea|zero|domain|nota|none|2\.0|da\b|cross|pubmed")


def sysname(s: str) -> str:
    """Normalised system name: backbone and size suffixes, '(ours)' and decorations removed."""
    x = s.lower().replace("(ours)", "").replace("ours", "")
    x = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", x)
    for _ in range(3):
        x = re.sub(rf"[\s\-_+/]*({BACKBONE}|base|large|xl|xxl|cased|uncased|lstm|bilstm)$", "", x.strip())
    x = re.sub(r"[\s\-_.+*†‡§]", "", x)
    x = re.sub(r"\[\d+\]$", "", x)
    if x.startswith("structuredprediction"):  # TANL, named by its paper title in some tables
        x = "tanl"
    x = {"graphr": "graphrel", "graphrel2p": "graphrel", "copyre": "copyr", "multidecoder": "copyr",
         "mrmeep": "mrmep", "bertem+mtb": "mtb", "bertemmtb": "mtb"}.get(x, x)
    return x or norm(s)


def matching(r: dict) -> str:
    t = (r["version"] + " " + r["setting"] + " " + r["metric"]).lower()
    if PARTIAL.search(t):
        return "partial"
    if EXACT.search(t):
        return "exact"
    return "none"


# dataset names that a paper uses for another dataset (checked in the papers, 2026-11-24)
PAPER_DATASET = {("44RHS6N2", "nyt10"): "nyt29",  # PMEI: "the preprocessed NYT10 ... released by (Takanobu et al. 2019)"
                 ("K6TIXUKZ", "ace"): "ace2005"}  # ATG: dataset "ACE", version "05" = ACE 05 (Walker et al. 2006)


def assign(r: dict) -> str | None:
    ds, ver, met, st = norm(r["dataset"]), norm(r["version"]), norm(r["metric"]), norm(r["setting"])
    if (r.get("paper_key"), ds) in PAPER_DATASET:
        ds = PAPER_DATASET[(r["paper_key"], ds)]
        ver = "" if ver in ("05", "2005", "10", "nyt10") else ver
    for name, c in CONFIGS.items():
        if ds not in c["ds"] and not (c.get("ds_or_ver") and ver in c["ds_or_ver"]):
            continue
        if c.get("ds_only") and ds not in c["ds_only"] and ver not in c["ds_only"]:
            continue
        if c.get("ds_or_ver") and ds not in c["ds_or_ver"] and ver not in c["ds_or_ver"]:
            continue
        if not re.search(c["ver"], ver):
            continue
        if not re.search(c["met"], met) or (EXCLUDE_METRIC.search(met) and not name.startswith("NYT10-Riedel")):
            continue
        if c.get("rel_only") and not re.search(r"rel|re\+?f|^re", met) and st not in ("relation",) and not re.search(r"^(micro|macro|strict)?f1?$", met):
            continue
        if "shot" in c:
            m = re.search(r"(\d+)\s*-?\s*way\D{0,3}(\d+)\s*-?\s*shot", (r["setting"] + " " + r["metric"]).lower())
            if not m or (int(m.group(1)), int(m.group(2))) != c["shot"] or NEG_SETTING_FEWREL.search(r["setting"].lower()):
                continue
        elif not STD_SETTING.search(st):
            continue
        mt = matching(r)
        if c["match"] in ("exact", "partial", "none") and mt != c["match"]:
            continue
        return name
    return None


def main() -> None:
    log = []
    R = [json.loads(l) for l in RECORDS.open(encoding="utf-8")]
    year = {r["paper_key"]: int(r["year"]) for r in csv.DictReader((DATA / "results_papers.csv").open(encoding="utf-8"))}
    title = {r["paper_key"]: r["title"] for r in csv.DictReader((DATA / "results_papers.csv").open(encoding="utf-8"))}
    log.append(f"records: {len(R)} from {len({r['paper_key'] for r in R})} papers")
    R = [r for r in R if r["split"].strip().lower() not in ("dev", "validation", "valid", "development")]
    log.append(f"1. test or unspecified split: {len(R)}")
    # tables reporting both entity and relation scores: a generic "F1" there is ambiguous (entity or relation)
    tab_metrics = defaultdict(set)
    for r in R:
        tab_metrics[(r["paper_key"], r["source"], r["table"])].add(norm(r["metric"]))
    ENTITY = re.compile(r"entity|ner")
    GENERIC = re.compile(r"^(micro|macro)?f1?(score)?(%|µ)?$")
    ambiguous = 0
    for r in R:
        mets = tab_metrics[(r["paper_key"], r["source"], r["table"])]
        r["ambiguous"] = (bool(GENERIC.search(norm(r["metric"]))) and any(ENTITY.search(m) for m in mets)
                          and "relation" not in r["setting"].lower())
        ambiguous += r["ambiguous"]
    R = [r for r in R if not r["ambiguous"]]
    log.append(f"1b. generic F1 in a table that also reports entity F1 (ambiguous): {ambiguous} dropped")
    for r in R:
        v = r["value"]
        r["v"] = v * 100 if isinstance(v, (int, float)) and 0 < v <= 1 else v
        r["config"] = assign(r) if isinstance(v, (int, float)) and 0 < r["v"] <= 100 else None
    R = [r for r in R if r["config"]]
    log.append(f"2. records in a configuration (standard setting): {len(R)} from {len({r['paper_key'] for r in R})} papers")
    human = [r for r in R if HUMAN.search(r["system"].lower())]
    R = [r for r in R if not HUMAN.search(r["system"].lower()) and not EXCLUDE_SYSTEM.search(r["system"].lower())]
    log.append(f"3. without ablations / oracles / human rows: {len(R)} ({len(human)} human-performance records kept aside)")

    # 4. proposed systems: one per (configuration, paper)
    systems = {}  # (config, sysname) -> row
    prop = defaultdict(list)
    for r in R:
        if r["proposed"]:
            prop[(r["config"], r["paper_key"])].append(r)
    own_names = defaultdict(set)
    for (cfg, key), rs in prop.items():
        best = max(rs, key=lambda r: r["v"])
        name = Counter(sysname(r["system"]) for r in rs).most_common(1)[0][0]
        for r in rs:
            own_names[cfg].add(sysname(r["system"]))
        systems[(cfg, f"{name}@{key}")] = dict(config=cfg, model=best["system"], key=name,
                                               model_raw=best.get("system_raw", best["system"]),  # name before 00_clean_records
                                               year=year[key], score=round(best["v"], 2),
                                               status="own paper", source=f"{key}", n_reports=len(rs),
                                               note=f"best of {len(rs)} test scores of the proposed model ({title[key][:60]})")
    log.append(f"4. proposed systems: {len(systems)}")
    # year of a system = year of the paper that proposes it, when that paper is in the corpus (any configuration)
    own_year = {}
    for r in R:
        if r["proposed"]:
            k = sysname(r["system"])
            own_year[k] = min(own_year.get(k, 9999), year[r["paper_key"]])
    # 5. baselines: once per configuration and system, unless proposed in the corpus
    base = defaultdict(list)
    for r in R:
        if not r["proposed"]:
            base[(r["config"], sysname(r["system"]))].append(r)
    nb = dropped_own = 0
    for (cfg, name), rs in base.items():
        if name in own_names[cfg]:
            dropped_own += 1
            continue
        vals = Counter(round(r["v"], 1) for r in rs)
        top, c = vals.most_common(1)[0]
        value = top if c > 1 or len(vals) == 1 else statistics.median(round(r["v"], 1) for r in rs)
        papers = {r["paper_key"] for r in rs}
        systems[(cfg, name)] = dict(config=cfg, model=Counter(r["system"] for r in rs).most_common(1)[0][0], key=name,
                                    year=min([year[k] for k in papers] + [own_year.get(name, 9999)]), score=round(value, 2),
                                    status="baseline",
                                    source=";".join(sorted(papers)), n_reports=len(rs),
                                    note=f"{len(papers)} citing paper(s); {len(vals)} distinct value(s); year = first report")
        nb += 1
    log.append(f"5. baselines kept once: {nb} (dropped because proposed in the corpus: {dropped_own})")

    # 6. duplicate items of the same paper (same system, same score, two Zotero keys): keep one
    seen = {}
    for k in sorted(systems, key=lambda k: (systems[k]["config"], systems[k]["key"], systems[k]["year"])):
        s = systems[k]
        d = (s["config"], s["key"], s["score"])
        if d in seen:
            del systems[k]
        else:
            seen[d] = k
    # 7. corroboration: the same score for the same system in at least two papers' tables (or in the
    #    verified consolidated file). Extraction labels are LLM output: a score read in one table only may
    #    carry the wrong dataset, metric or system label. Non-corroborated scores get status `unverified`.
    clean_vals = defaultdict(set)
    MAPC = {"NYT24-exact", "NYT24-partial", "NYT29", "WebNLG-exact", "WebNLG-partial", "TACRED", "SemEval2010T8",
            "DocRED", "Re-TACRED"}
    for c in csv.DictReader((OUT / "benchmark_clean.csv").open(encoding="utf-8")):
        if c["status"] != "dropped" and c["config"] in MAPC:
            clean_vals[(c["config"], sysname(c["model"]))].add(round(float(c["score"]), 1))
    reports = defaultdict(list)  # (config, sysname) -> [(paper, value)]
    for r in R:
        reports[(r["config"], sysname(r["system"]))].append((r["paper_key"], round(r["v"], 1)))
    for s in systems.values():
        vals = reports[(s["config"], s["key"])]
        papers = {p for p, v in vals if abs(v - s["score"]) <= 0.15}
        consolidated = any(abs(v - s["score"]) <= 0.15 for v in clean_vals.get((s["config"], s["key"]), ()))
        s["corroborated"] = len(papers) >= 2 or consolidated
        s["n_papers_same_value"] = len(papers)
        if not s["corroborated"] and s["status"] == "baseline":  # a paper's own headline score is kept as is
            s["status"] += " (unverified)"
    log.append(f"6-7. systems after merging duplicate items: {len(systems)}; own paper or corroborated baseline: "
               f"{sum('unverified' not in s['status'] for s in systems.values())}")

    # 8. verification of the top scores against the papers (data/topk_verification.csv): ok, corrected,
    #    moved to the right configuration, or dropped
    vfile = DATA / "topk_verification.csv"
    applied = Counter()
    if vfile.exists():
        for v in csv.DictReader(vfile.open(encoding="utf-8")):
            hits = [k for k, s in systems.items() if s["config"] == v["config"] and v["system"] in (s["model"], s.get("model_raw"))
                    and abs(s["score"] - float(v["extracted_score"])) < 0.01]
            if not hits:  # already merged with another name of the same system (aliases)
                applied[f"{v['verdict']} (merged under another name)"] += 1
                continue
            assert len(hits) == 1, (v["config"], v["system"], v["extracted_score"], len(hits))
            s = systems[hits[0]]
            if v["verdict"] == "drop":
                del systems[hits[0]]
            else:
                if v["new_score"]:
                    s["score"] = float(v["new_score"])
                if v["new_config"]:
                    s["config"] = v["new_config"]
                s["status"] = s["status"].replace(" (unverified)", "").replace(" (checked in paper)", "") + " (checked in paper)"
                s["note"] = f"checked: {v['verdict']}; {v['note']} [{v['source']}]"
            applied[v["verdict"]] += 1
        # a system moved into a configuration where it already was: keep the checked entry
        best = {}
        for k, s in list(systems.items()):
            d = (s["config"], s["key"])
            if d in best:
                other = systems[best[d]]
                drop = k if "checked" in other["status"] or "checked" not in s["status"] else best[d]
                del systems[drop]
                if drop == best[d]:
                    best[d] = k
            else:
                best[d] = k
    log.append(f"8. top scores checked in the papers: {dict(applied)}")

    for s in systems.values():
        s.pop("model_raw", None)
    rows = sorted(systems.values(), key=lambda s: (s["config"], -s["score"]))
    with (WOUT / "benchmark_records.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["config", "model", "key", "year", "score", "status", "corroborated", "n_papers_same_value",
                               "source", "n_reports", "note"])
        w.writeheader()
        w.writerows(rows)
    with (WOUT / "configurations_records.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["config", "dataset", "version", "setting", "metric", "matching", "n_test", "unit"])
        w.writeheader()
        for k, c in CONFIGS.items():
            w.writerow(dict(config=k, dataset=k.split("-")[0], version="", setting="standard supervised" if "shot" not in c else
                            f"{c['shot'][0]}-way {c['shot'][1]}-shot", metric=("accuracy" if c["met"] == ACC else c["met"][:20]),
                            matching=c["match"], n_test=c["n"] or "", unit=c["unit"]))
    # check against the cleaned consolidated file (same configuration, same normalised system name)
    MAP = {"NYT24-exact": "NYT24-exact", "NYT24-partial": "NYT24-partial", "NYT29": "NYT29", "WebNLG-exact": "WebNLG-exact",
           "WebNLG-partial": "WebNLG-partial", "TACRED": "TACRED", "SemEval2010T8": "SemEval2010T8", "DocRED": "DocRED",
           "Re-TACRED": "Re-TACRED"}
    clean = [r for r in csv.DictReader((OUT / "benchmark_clean.csv").open(encoding="utf-8")) if r["status"] != "dropped"]
    check = []
    by = defaultdict(list)
    for s in rows:
        by[(s["config"], s["key"])].append(s)
        by[("*" + s["config"].split("-")[0], s["key"])].append(s)
    for c in clean:
        if c["config"] not in MAP:
            continue
        k = sysname(c["model"])
        hits = by.get((MAP[c["config"]], k)) or by.get(("*" + c["config"].split("-")[0], k)) or []
        h = min(hits, key=lambda s: abs(s["score"] - float(c["score"]))) if hits else None
        check.append(dict(config=c["config"], model=c["model"], consolidated=c["score"], extracted=h["score"] if h else "",
                          extracted_config=h["config"] if h else "", status=h["status"] if h else "",
                          agree="" if not h else abs(h["score"] - float(c["score"])) <= 0.15))
    with (WOUT / "records_check.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["config", "model", "consolidated", "extracted", "extracted_config", "status", "agree"])
        w.writeheader()
        w.writerows(check)
    found = [c for c in check if c["extracted"] != ""]
    log.append(f"check vs consolidated: {len(check)} consolidated scores, {len(found)} found in the records, "
               f"{sum(c['agree'] is True for c in found)} within 0.15 point")
    counts = Counter(s["config"] for s in rows)
    corr = Counter(s["config"] for s in rows if "unverified" not in s["status"])
    log.append("systems per configuration: all / own paper or corroborated (top scores of the latter)")
    for k in CONFIGS:
        top = ", ".join(f"{s['model'][:18]} {s['score']:g}" for s in rows if s["config"] == k and "unverified" not in s["status"])
        log.append(f"  {k:20} {counts[k]:3} / {corr[k]:3}   {top[:150]}")
    (WOUT / "records_log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
