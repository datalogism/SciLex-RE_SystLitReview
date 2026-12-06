"""Dataset papers of the revised release (Section 5 of the article).

    python 01_dataset_analysis.py                    # consolidated review (default), standard library only
    python 01_dataset_analysis.py --source release   # release of 2026-11-18, as in the first revision draft
    python 02_dataset_figures.py                     # figures (matplotlib)

Default inputs: the papers, collections and tags of the consolidated SciLEx review (Survey2026),
frozen in ../00_corpus/papers.csv (2026-11-19: 93 dataset papers, i.e. the release's 91 plus
WebNLG+ 2020 and WebNLG-IT; AREEj and FIRE, absent from the review, are kept from the release).
Each paper is mapped to its release key (DOI, then title) so that the curated tables below apply.
With --source release, the frozen inputs of ../03_annotation/data (release of 2026-11-18):
  - the 91 papers of the release's Dataset collection (release_metadata.csv);
  - their V7 codes (corpus_release.bib). A paper of the first version whose codes were lost in
    the release (supplementary file v1_papers_without_codes_in_release.csv) falls back on its
    V6 codes (corpus_v1.bib), translated into V7 with the migration rules of
    grid_mapping_v6_v7.csv, exactly as for the other first-version papers. Values whose rule
    says 're-check' are left out, so these papers are unknown on the dimensions without a rule
    (e.g. ObjectGrounding, SupervisionSource).
  - the evaluation datasets of the model and benchmark papers (DATASET_EVAL; V6 DATASET with
    the same fallback), to measure the adoption of each dataset.

Normalisation: values are matched case-insensitively against the V7 vocabulary ('Ri' -> RI,
'1E3' -> 1e3); '?' (to fill in) is ignored; NSP / NA / Nsp count as 'not stated'.
Tasks: the subsumption rule of the V7 guideline is applied (RE => RC + RI), and the raw
counts are kept in the outputs.

Outputs (outputs/): dataset_papers.csv (one row per paper), dataset_stats.json (every figure
quoted in the text), adoption.csv, tab_dataset_domains.tex, tab_datasets_<group>.tex.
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
AM = HERE.parent / "03_annotation"
sys.path.insert(0, str(AM))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("v1rel", AM / "07_v1_vs_release.py")
v1rel = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1rel)
from common import read_csv  # noqa: E402

DATA, OUT = AM / "data", HERE / "outputs"
OUT.mkdir(exist_ok=True)
ARTICLE_BIB = HERE.parent / "00_corpus" / "article_references.bib"

NOT_STATED = {"nsp", "na", "ns", "none?"}
TASKS = ["NER", "CR", "ET", "EL", "RI", "RC", "RE"]
DOMAIN_GROUPS = ["Encyclopedic", "News", "Biomedical", "Scientific", "Other"]
GROUP_TITLE = {"Encyclopedic": "encyclopedic", "News": "news", "Biomedical": "biomedical",
               "Scientific": "scientific", "Other": "other-domain"}
SCALE_DIMS = ["NB_DOC", "NB_SENT", "NB_TRIPLES", "NB_REL_TYPE", "NB_ENTITY", "NB_ENTITY_TYPE"]
DIMS = ["TASK", "LANG", "LANG_ORIGIN", "DOMAIN", "TEXT_SOURCE", "KB_SOURCE", "DERIVED_FROM", "GRANULARITY",
        "MANUAL_ANNOTATION", "SUPERVISION_SOURCE", "OBJECT_GROUNDING", "RELATION_GROUNDING", "DATATYPE_PROP",
        "NEGATIVE_EXAMPLES", "DATASET_SPLIT", "SELECTION_METHOD", "NER_TOOL", "TAGGING_SCHEME",
        "NESTED_ENTITIES", "ENTITY_OFFSETS", "DATASET_CREATED", "PTM", "HUMAN_BASELINE",
        "PRETRAIN_OVERLAP_RISK", "ARTEFACT_AVAILABILITY", "LICENSE"] + SCALE_DIMS
EXPERT_DIMS = ["GRANULARITY", "DOMAIN", "LANG", "MANUAL_ANNOTATION", "KB_SOURCE", "TEXT_SOURCE", "SUPERVISION_SOURCE",
               "TRAINING_REGIME", "BACKBONE_FAMILY", "INPUT", "EVAL_SETTING", "SURVEY_TYPE", "NB_REL_TYPE", "NB_TRIPLES"]

# Names under which model and benchmark papers report a dataset (DATASET_EVAL), per dataset
# paper (release key). Names are compared after removing case and non-alphanumerics. Only
# explicit names are attributed: a bare 'NYT' or 'ACE' (version unstated) is counted apart.
ALIASES = {
    "BKLQPADW": ["TACRED"], "N2ISBFCQ": ["TACREV", "TACREDRevisited"], "3AUKE7AX": ["ReTACRED"],
    "IN5FIFNL": ["DocRED"], "AE3RJI3K": ["ReDocRED", "RevisitedDocRED"], "T7993HCN": ["Re2DocRED"],
    "SJHF5GGH": ["DocREDFE"], "92VHKRN6": ["FewRel", "FewRel1", "FewRel10"], "MFJDJ7BI": ["FewRel2", "FewRel20"],
    "RB9PWJB9": ["NYT10", "NYT10d", "NYTFreebase", "Riedel"], "HEN2B37C": ["NYTMulti", "NYT24", "NYT29", "NYTCopyRE"],
    "DERY837U": ["NYT11", "NYT10HRL", "NYT11HRL", "NYT10sub", "NYT11plus"], "459ER59H": ["NYTH"],
    "RDTR2WAH": ["NYTFB"], "BGS43F4R": ["ACE2004", "ACE2005", "ACE04", "ACE05", "ACE2003", "ACE2007"],
    "CRAP763D": ["SemEval2010Task8", "SemEval2010", "SemEval2010T8", "SemEvalTask8"],
    "WCF9PTF7": ["WebNLG"], "5QB8DCKH": ["WebNLGDBpedia"], "NSQ4XCHC": ["CDR", "BC5CDR", "BioCreativeVCDR"],
    "7RLLJ7RY": ["ADE"], "GK849GTP": ["SciERC"], "42CYGW9H": ["CoNLL04", "CoNLL2004"],
    "7I5Q34CH": ["CoNLL03", "CoNLL2003"], "V9534JPG": ["GDA"], "SKWX36GL": ["ChemProt"],
    "4LADTQTF": ["GENIA"], "38PDRCYH": ["TimeBank", "TimeBank12"], "QTJ2WQZQ": ["TempEval3", "TempEval"],
    "LDB8GNAD": ["HiEve"], "3BQ2P6W7": ["MATRES"], "DEVX86EF": ["MAVENERE"], "88PEC6YW": ["TACKBP", "TACKBP2015", "KBP"],
    "QGX4E6YD": ["GoogleRE"], "UX7JMMGZ": ["TREx"], "AX5ZPUR7": ["GDS"], "WAR4XJ4J": ["WikiHop"],
    "J9HCS228": ["NAry", "PengNAry", "DrugGeneMutation"], "7C8ULMP9": ["SemEval2018", "SemEval2018Task7"],
    "G2VJTD8B": ["ClinicalTempEval", "THYME"], "N6K8UJ4Q": ["KnowledgeNet"], "QT7A8GPI": ["WikiKB", "Wikidata"],
    "H6923JUL": ["WikiNRE", "GeoNRE"], "A3A8JQ2C": ["WikiZSL"], "F9TAPCVF": ["LifelongFewRel"],
    "5MDSCN59": ["XWikiRE"], "2C962CQ6": ["BioRelEx"], "JPVSULWN": ["WikiGen"], "U2GLANAW": ["WikiBio"],
    "3CFEJDHK": ["GenWiki"], "EA3SCXRS": ["SciREX"], "WT9S3LG6": ["CASIE"], "WVLFTA65": ["WLP", "WNUT2020"],
    "86GUZAF4": ["CodRED"], "8GETMBZI": ["HacRED"], "BT2TGR2Q": ["TEKGEN", "KELM"], "CIHXTABI": ["DWIE"],
    "LGEXI3L6": ["FewShotTACRED", "FSLTACRED"], "Q465FMQF": ["WikiGraphs"], "RW5HV6YN": ["WikiEvents"],
    "Z6KNUJ6N": ["REBEL"], "36QW3H6C": ["Biographical"], "4PG6CNBP": ["WDV"], "GPZT9EKI": ["FREDo"],
    "HMPYVTNI": ["HyperRED"], "RKNZAIZG": ["BioRED"], "YKXRD4SU": ["CrossRE"], "MMPFE9HR": ["Text2KGBench"],
    "NY29XKFY": ["REDFM", "SREDFM"], "VZXI24Q8": ["RELD"], "VFTNZ9WA": ["SciER"], "V6849U7K": ["RadGraphXL"],
    "HPGC2XTN": ["FIRE"], "I9SK9377": ["EnzChemRED"], "36KD5PU8": ["FREDC"], "8M95BTAM": ["FRACAS"],
    "HNRGGQMK": ["ReactRE", "FewRelMeta"], "25V2HHKM": ["COFun"], "D5BJEJ9H": ["PolyNERE"],
    "86B2I592": ["ArSRED"], "ZJBCXDTW": ["MASSIVEAMR"], "V3SIV4DA": ["GermanBiographical"],
    "ETH4Z466": ["WebNLG2020", "WebNLGplus2020", "WebNLG2020Bilingual"], "PG4RWSTE": ["WebNLGIT"],  # live keys
}
# Readable labels where the Zotero short title is missing or unusual
LABELS = {"BGS43F4R": "ACE", "NSQ4XCHC": "CDR", "CRAP763D": "SemEval-2010 T8", "42CYGW9H": "CoNLL04",
          "SKWX36GL": "ChemProt", "7RLLJ7RY": "ADE", "V9534JPG": "GDA (RENET)", "AE3RJI3K": "Re-DocRED",
          "3AUKE7AX": "Re-TACRED", "MFJDJ7BI": "FewRel 2.0", "N2ISBFCQ": "TACREV", "WAR4XJ4J": "WikiHop",
          "NY29XKFY": "REDFM", "7I5Q34CH": "CoNLL03", "RB9PWJB9": "NYT10", "HEN2B37C": "NYT-Multi",
          "DERY837U": "NYT11-HRL", "459ER59H": "NYT-H", "RDTR2WAH": "NYT-FB", "GK849GTP": "SciERC",
          "IN5FIFNL": "DocRED", "BKLQPADW": "TACRED", "92VHKRN6": "FewRel", "AX5ZPUR7": "GDS",
          "U2GLANAW": "WikiBio", "BT2TGR2Q": "TEKGEN", "CIHXTABI": "DWIE", "HMPYVTNI": "HyperRED",
          "RKNZAIZG": "BioRED", "YKXRD4SU": "CrossRE", "MMPFE9HR": "Text2KGBench", "T7993HCN": "Re2-DocRED",
          "GPZT9EKI": "FREDo", "VFTNZ9WA": "SciER", "HPGC2XTN": "FIRE", "25V2HHKM": "CO-Fun",
          "5QB8DCKH": "WebNLG++", "3JFPM3GP": "LLMpedia", "TVW3VRQN": "LLMpedia (demo)", "WSM29SP6": "GPTKB 2.0",
          "38PDRCYH": "TimeBank 1.2", "QTJ2WQZQ": "TempEval-3", "88PEC6YW": "TAC-KBP 2015", "QGX4E6YD": "GoogleRE",
          "UX7JMMGZ": "T-REx", "4LADTQTF": "GENIA", "G2VJTD8B": "Clinical TempEval", "J9HCS228": "N-ary (Peng)",
          "7C8ULMP9": "SemEval-2018 T7", "WCF9PTF7": "WebNLG",
          "ETH4Z466": "WebNLG+ 2020", "PG4RWSTE": "WebNLG-IT"}  # live keys (added after the release)
# Release codes that are implausible on their face (likely 'NA' entered as 1e9 or a slip of one bin);
# they are left out of the statistics and reported for correction in the release.
SUSPECT = {"7I5Q34CH": ["NB_REL_TYPE", "NB_TRIPLES"],   # CoNLL03: NER only, 1e9 relation types / triples
           "G2VJTD8B": ["NB_SENT"],                    # Clinical TempEval: 1e9 sentences
           "3CFEJDHK": ["NB_ENTITY_TYPE"],             # GenWiki: 1e9 entity types
           "7C8ULMP9": ["NB_SENT", "NB_TRIPLES", "NB_ENTITY"],  # SemEval-2018 T7: 1e7 sentences, 1e6 triples for 500 abstracts
           "YKXRD4SU": ["NB_TRIPLES"],                 # CrossRE: 1e6 triples for about 17k relation instances
           "RB9PWJB9": ["LANG"], "HEN2B37C": ["LANG"]}  # NYT10, NYT-Multi: coded Multi, English only
# Original datasets and their corrected versions (original key, corrected key, year of the correction)
VERSION_PAIRS = [("TACRED", "BKLQPADW", "TACREV", "N2ISBFCQ", 2020), ("TACRED", "BKLQPADW", "Re-TACRED", "3AUKE7AX", 2021),
                 ("DocRED", "IN5FIFNL", "Re-DocRED", "AE3RJI3K", 2022)]


def k(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


# --source live (default): papers, collections and tags of the consolidated SciLEx review
# (../00_corpus/papers.csv, frozen by snapshot/00_freeze_snapshot.py). --source release: the
# release of 2026-11-18 (../03_annotation/data). The live library is a different Zotero group,
# so each live paper is mapped to its release key (DOI, then title) to keep the curated tables
# above; papers added after the release keep their live key.
SOURCE = "release" if "--source=release" in sys.argv or sys.argv[-2:] == ["--source", "release"] else "live"
SNAPSHOT = HERE.parent / "00_corpus" / "papers.csv"
LIVE_FIXED = ["RB9PWJB9", "HEN2B37C"]  # NYT10, NYT-Multi: LANG:Multi removed in the review


PARTIAL_V7 = 2  # at most this many V7 expert dimensions = targeted corrections, not a V7 coding
RELEASE_ONLY: list[str] = []  # release dataset papers absent from the live review (kept, from the release)


def live_inputs(release_meta: dict, rel_bib: dict, release_tags: dict) -> tuple[dict, dict]:
    csv.field_size_limit(10**9)
    # Both libraries may hold one item per collection for the same paper: match items globally,
    # pairing first the items that share a collection and that the curated tables above use.
    by_doi, by_title = defaultdict(list), defaultdict(list)
    for key, r in release_meta.items():
        doi = (r["DOI"] or "").lower().strip()
        if doi and doi != "na":
            by_doi[doi].append(key)
        by_title[v1rel.title_key(r["title"])].append(key)
    curated = set(ALIASES) | set(LABELS) | set(SUSPECT)
    with SNAPSHOT.open(encoding="utf-8", newline="") as f:
        live = list(csv.DictReader(f))
    pairs = []
    for i, r in enumerate(live):
        doi = (r["DOI"] or "").lower().strip()
        cols = [c for c in r["zotero_collections"].split(";") if c]
        cands = dict.fromkeys((by_doi.get(doi, []) if doi and doi != "na" else [])
                              + by_title.get(v1rel.title_key(r["title"]), []))
        for c in cands:
            shared = sum(f"/ {x}" in release_meta[c]["zotero_collections"] for x in cols)
            pairs.append((shared, c in curated, -i, i, c))
    match, used = {}, set()
    for *_, i, c in sorted(pairs, reverse=True):
        if i not in match and c not in used:
            match[i] = c
            used.add(c)
    meta, tags = {}, {}
    for i, r in enumerate(live):
        key = match.get(i, r["zotero_key"])
        cols = ";".join(f"Live / {c}" for c in r["zotero_collections"].split(";") if c)
        meta[key] = {"zotero_key": key, "live_key": r["zotero_key"], "title": r["title"], "DOI": r["DOI"],
                     "date": r["date"], "zotero_collections": cols, "crossref_cited_by": r["crossref_cited_by"]}
        tags[key] = r["tags"]
        if key not in rel_bib:
            rel_bib[key] = {"shorttitle": r["shortTitle"], "author": r["authors"].replace(";", " and "),
                            "year": (re.search(r"(19|20)\d\d", r["date"]) or [""])[0]}
    # release dataset papers that never entered the live review: kept as in the release
    live_ids = {(m["DOI"] or "").lower() for m in meta.values()} | {v1rel.title_key(m["title"]) for m in meta.values()}
    for key, r in release_meta.items():
        if "/ Dataset" in r["zotero_collections"] and key not in meta and not (
                {(r["DOI"] or "").lower(), v1rel.title_key(r["title"])} & live_ids):
            meta[key] = dict(r)
            tags[key] = release_tags.get(key, "")
            RELEASE_ONLY.append(r["title"])
    return meta, tags


def grid_vocab() -> dict[str, dict[str, str]]:
    vocab = {}
    for r in read_csv("grid_v7.csv"):
        vals = re.split(r"\s*[,;·]\s*|\s+…\s*", r["Allowed values"])
        vals = [re.sub(r"^(Text|Graph|Repr\.|Other):\s*", "", v).strip() for v in vals]
        vocab[r["tag"]] = {k(v): v for v in vals if v and "…" not in v and "(" not in v}
    return vocab


def norm_bin(v: str) -> int | None:
    m = re.fullmatch(r"(?:1e|10\^?)(\d)", v.strip().lower().translate(v1rel.SUPERSCRIPT))
    return int(m.group(1)) if m else None


def clean_values(dim: str, values, vocab, task_map) -> tuple[list[str], bool]:
    """Normalised values and whether the dimension was explicitly coded 'not stated'."""
    out, ns = [], False
    for v in sorted(values):  # tags come from sets: sort them so that the output is reproducible
        v = v.strip()
        if not v or v == "?":
            continue
        if k(v) in NOT_STATED:
            ns = True
            continue
        if dim in SCALE_DIMS:
            b = norm_bin(v)
            if b is not None and b not in out:
                out.append(b)
            continue
        if dim == "TASK" and k(v) in task_map:
            v = task_map[k(v)]
            if not v:
                continue
        v = vocab.get(dim, {}).get(k(v), v)
        if v not in out:
            out.append(v)
    if dim in SCALE_DIMS:  # several orders of magnitude coded (e.g. two annotators): keep the largest first
        out.sort(reverse=True)
    return out, ns and not out


def main() -> None:
    vocab = grid_vocab()
    vocab["KB_SOURCE"]["mesh"] = "MeSH"
    vocab["LANG"]["en"] = "English"
    vocab["NER_TOOL"].update({"standfordnlp": "CoreNLP", "stanfordnlp": "CoreNLP", "standfordner": "StanfordNER"})
    task_map = {k(r["old_value"]): r["new_value"] for r in read_csv("grid_mapping_v6_v7.csv")
                if r["old_dimension"] == "TASK" and r["old_value"] != "*"}
    task_map.update({"re": "RE", "rc": "RC", "ri": "RI", "ner": "NER", "el": "EL", "cr": "CR", "et": "ET",
                     "eventextraction": "EventExtraction", "g2t": "G2T", "graphtotext": "G2T"})
    exact, wildcard = v1rel.load_mapping()
    meta = {r["zotero_key"]: r for r in read_csv("release_metadata.csv")}
    rel, rel_bib = {}, {}
    text = (DATA / "corpus_release.bib").read_text(encoding="utf-8")
    for m in re.finditer(r"@\w+\{[^,\n]+,(.*?)\n\}\s*(?=@|\Z)", text, flags=re.S):
        body = m.group(1)
        f = lambda n: (re.search(r"\n\s*" + n + r"\s*=\s*\{(.*?)\},?\s*(?=\n\s*[a-z_]+\s*=|\Z)", body, flags=re.S) or [None, ""])[1]
        zk = f("eprint").strip()
        rel[zk] = {"keywords": f("keywords")}
        rel_bib[zk] = {"shorttitle": v1rel.clean(f("shorttitle")), "author": v1rel.clean(f("author")),
                       "year": f("year").strip()}
    v1 = v1rel.entries(DATA / "corpus_v1.bib")
    v1_by_doi = defaultdict(list)
    v1_by_title = defaultdict(list)
    for e in v1:
        if e["doi"]:
            v1_by_doi[e["doi"]].append(e)
        v1_by_title[v1rel.title_key(e["title"])].append(e)
    grid_dims = {r["tag"] for r in read_csv("grid_v7.csv")}

    # cite keys of the article
    cite_doi, cite_title = {}, {}
    for e in re.split(r"\n@", ARTICLE_BIB.read_text(encoding="utf-8")):
        km = re.match(r"\w+\{([^,]+),", e)
        if not km:
            continue
        d = re.search(r"\bdoi\s*=\s*[{\"]([^}\"]+)", e, re.I)
        t = re.search(r"\btitle\s*=\s*\{(.*?)\},?\s*\n", e, re.I | re.S)
        if d:
            cite_doi.setdefault(d.group(1).strip().lower().replace("https://doi.org/", ""), km.group(1).strip())
        if t:
            cite_title.setdefault(v1rel.title_key(t.group(1)), km.group(1).strip())

    tags = {r["zotero_key"]: r["tags"] for r in read_csv("release_tags.csv")}
    if SOURCE == "live":
        meta, tags = live_inputs(meta, rel_bib, tags)
        for key in LIVE_FIXED:  # corrected in the review (dataset_analysis/03_push_corrections.py)
            SUSPECT.pop(key, None)

    def tag_codes(s: str) -> dict[str, set[str]]:
        out = defaultdict(set)
        for t in s.split(";"):
            dim, sep, value = t.partition(":")
            dim, value = dim.strip().upper(), value.strip()
            if sep and value and value != "?" and "-AUTO" not in dim:
                out[dim].add(value)
        return out

    def release_codes(key: str) -> tuple[dict, str]:
        c = tag_codes(tags.get(key, ""))
        # enrichment tags (TASK, PTM, DATASET_EVAL from PapersWithCode) do not make a paper coded
        n_v7 = sum(1 for d in EXPERT_DIMS if c.get(d))
        if n_v7 > PARTIAL_V7:
            return c, "V7"
        doi = (meta[key]["DOI"] or "").lower()
        cands = v1_by_doi.get(doi, []) + v1_by_title.get(v1rel.title_key(meta[key]["title"]), [])
        if cands:
            best = max(cands, key=lambda x: len(v1rel.codes(x["keywords"])))
            v6 = v1rel.to_v7(v1rel.codes(best["keywords"]), exact, wildcard)
            if n_v7:  # a few V7 corrections on a V6-migrated paper: they replace their dimensions only
                return {**v6, **{d: c[d] for d in EXPERT_DIMS if c.get(d)}}, "V6 migrated"
            return v6, "V6 migrated"
        return c, ("V7" if n_v7 else "not coded")

    # ---------- dataset papers ----------
    ds_keys = [key for key, r in meta.items() if "/ Dataset" in r["zotero_collections"]]
    papers = []
    for key in ds_keys:
        m = meta[key]
        raw, source = release_codes(key)
        if source == "not coded":  # keep enrichment tags out of the statistics
            raw = {}
        p = {"key": key, "title": v1rel.clean(m["title"]), "doi": (m["DOI"] or "").lower(),
             "year": int(re.search(r"(19|20)\d\d", m["date"]).group(0)), "codes_from": source}
        doi = p["doi"]
        p["origin"] = "first version" if (doi and doi != "na" and doi in v1_by_doi) or v1rel.title_key(m["title"]) in v1_by_title else "added"
        b = rel_bib.get(key, {})
        first_author = (b.get("author", "").split(" and ")[0].split()[-1:] or [""])[0]
        p["label"] = LABELS.get(key) or b.get("shorttitle") or first_author or p["title"][:30]
        p["cite"] = cite_doi.get(doi.replace("https://doi.org/", "")) or cite_title.get(v1rel.title_key(m["title"]), "")
        p["also_types"] = [t for t in ("Model or Method", "Review or State of the art", "Benchmark") if f"/ {t}" in m["zotero_collections"]]
        try:
            p["citations"] = int(float(m["crossref_cited_by"])) if m["crossref_cited_by"] not in ("", "NA") else None
        except ValueError:
            p["citations"] = None
        for d in DIMS:
            vals, ns = clean_values(d, raw.get(d, []), vocab, task_map)
            p[d] = vals
            p[d + "_ns"] = ns
        for d in SUSPECT.get(key, ()):  # implausible codes, left out until corrected in the release
            p[d] = []
        raw_tasks = list(p["TASK"])
        p["TASK_raw"] = raw_tasks
        t = set(raw_tasks)
        if "RE" in t:
            t |= {"RC", "RI"}
        p["TASK"] = [x for x in TASKS if x in t] + sorted(x for x in t if x not in TASKS)
        doms = p["DOMAIN"]
        p["domain_inferred"] = False
        if not doms:  # V6-migrated papers often lack a domain: infer it from the text source
            src = set(p["TEXT_SOURCE"]) | set(p["KB_SOURCE"])
            inferred = next((d for d, s in (("Encyclopedic", {"Wikipedia", "Wikidata", "DBpedia"}),
                                            ("News", {"NYT", "Reuters", "LDC", "DeutscheWelle"}),
                                            ("Biomedical", {"PubMed", "MeSH", "UMLS"})) if s & src), None)
            if inferred:
                doms, p["domain_inferred"] = [inferred], True
        if len(doms) > 2 or "Multi" in doms:  # V7 allows two domains at most: more = multi-domain
            p["group"] = "Other"
        else:
            p["group"] = next((g for g in DOMAIN_GROUPS[:-1] if g in doms), "Other" if doms else "Not coded")
        if {"Sentence", "Document"} <= set(p["GRANULARITY"]):
            p["GRANULARITY"] = ["Both"]
        papers.append(p)

    # ---------- adoption: model and benchmark papers evaluating on each dataset ----------
    alias_to_key = {k(a): key for key, al in ALIASES.items() for a in al}
    for p in papers:
        for n in p["DATASET_CREATED"]:
            alias_to_key.setdefault(k(n), p["key"])
    users = defaultdict(set)
    user_year = {}
    unversioned = Counter()
    eval_papers, seen = 0, set()
    for key, r in meta.items():
        if not any(f"/ {t}" in r["zotero_collections"] for t in ("Model or Method", "Benchmark")):
            continue
        ident = (r["DOI"] or "").lower() or v1rel.title_key(r["title"])
        if ident in seen:
            continue
        seen.add(ident)
        raw, _ = release_codes(key)
        names = [v for v in raw.get("DATASET_EVAL", []) if v.strip() not in ("?", "")]
        if not names:
            continue
        eval_papers += 1
        ym = re.search(r"(19|20)\d\d", r["date"] or "")
        user_year[ident] = int(ym.group(0)) if ym else None
        hit = set()
        for n in names:
            kk = k(n)
            if kk in alias_to_key:
                hit.add(alias_to_key[kk])
            elif kk in ("nyt", "ace", "semeval", "conll"):
                unversioned[kk.upper()] += 1
        for h in hit:
            users[h].add(ident)
    for p in papers:
        p["adoption"] = len(users.get(p["key"], ()))

    # ---------- statistics ----------
    n = len(papers)
    coded = [p for p in papers if p["codes_from"] != "not coded"]
    cnt = lambda ps, d: Counter(v for p in ps for v in p[d])
    known = lambda ps, d: [p for p in ps if p[d]]

    def share(ps, d, pred):
        kn = known(ps, d)
        return [sum(1 for p in kn if pred(p[d])), len(kn)]

    stats = {"papers": n, "codes_from": Counter(p["codes_from"] for p in papers),
             "origin": Counter(p["origin"] for p in papers),
             "year_min": min(p["year"] for p in papers), "year_max": max(p["year"] for p in papers),
             "also_model_paper": sum(1 for p in papers if "Model or Method" in p["also_types"]),
             "model_benchmark_papers_with_eval": eval_papers}
    stats["tasks"] = {"coded": len(known(papers, "TASK")), "with_subsumption": cnt(papers, "TASK"),
                      "raw": Counter(v for p in papers for v in p["TASK_raw"])}
    stats["tasks"]["re_without_ner"] = sum(1 for p in papers if "RE" in p["TASK"] and "NER" not in p["TASK"])
    gran = Counter(p["GRANULARITY"][0] if p["GRANULARITY"] else ("NSP" if p["GRANULARITY_ns"] else "unknown") for p in papers)
    stats["granularity"] = gran
    langs = known(papers, "LANG")
    stats["lang"] = {"coded": len(langs), "english_only": sum(1 for p in langs if p["LANG"] == ["English"]),
                     "including_english": sum(1 for p in langs if "English" in p["LANG"]),
                     "no_english": sum(1 for p in langs if "English" not in p["LANG"]),
                     "multilingual": sum(1 for p in langs if len(p["LANG"]) > 1 or "Multi" in p["LANG"]),
                     "values": cnt(langs, "LANG"), "translated": sum(1 for p in papers if "Translated" in p["LANG_ORIGIN"])}
    stats["manual_annotation"] = Counter(p["MANUAL_ANNOTATION"][0] if p["MANUAL_ANNOTATION"] else "unknown" for p in papers)
    stats["supervision"] = {"coded": len(known(papers, "SUPERVISION_SOURCE")), "values": cnt(papers, "SUPERVISION_SOURCE")}
    stats["text_source"] = {"coded": len(known(papers, "TEXT_SOURCE")), "values": cnt(papers, "TEXT_SOURCE")}
    stats["kb_source"] = {"coded": len(known(papers, "KB_SOURCE")), "values": cnt(papers, "KB_SOURCE"),
                          "any_kb": sum(1 for p in papers if set(p["KB_SOURCE"]) - {"None"})}
    stats["wikipedia_text_or_kb"] = sum(1 for p in papers if "Wikipedia" in p["TEXT_SOURCE"] or {"Wikidata", "DBpedia"} & set(p["KB_SOURCE"]))
    stats["domain"] = {"coded": len(known(papers, "DOMAIN")), "values": cnt(papers, "DOMAIN"),
                       "group": Counter(p["group"] for p in papers)}
    stats["object_grounding"] = {"coded": len(known(papers, "OBJECT_GROUNDING")), "values": cnt(papers, "OBJECT_GROUNDING")}
    stats["relation_grounding"] = {"coded": len(known(papers, "RELATION_GROUNDING")), "values": cnt(papers, "RELATION_GROUNDING")}
    stats["datatype"] = {"coded": len(known(papers, "DATATYPE_PROP")), "values": cnt(papers, "DATATYPE_PROP")}
    for d in ("NEGATIVE_EXAMPLES", "TAGGING_SCHEME", "NESTED_ENTITIES", "ENTITY_OFFSETS", "PRETRAIN_OVERLAP_RISK",
              "HUMAN_BASELINE", "DATASET_SPLIT", "SELECTION_METHOD", "NER_TOOL", "ARTEFACT_AVAILABILITY", "LICENSE", "PTM"):
        stats[d.lower()] = {"coded": len(known(papers, d)), "values": cnt(papers, d)}
    stats["derived"] = sum(1 for p in papers if [x for x in p["DERIVED_FROM"] if x not in ("NA",)])

    scale = {}
    for d in SCALE_DIMS:
        vals = [p[d][0] for p in papers if p[d]]
        scale[d] = {"coded": len(vals), "min": min(vals, default=None), "median": statistics.median(vals) if vals else None,
                    "max": max(vals, default=None), "bins": Counter(vals)}
    stats["scale"] = scale

    # domain comparison
    def med(ps, d):
        v = [p[d][0] for p in ps if p[d]]
        return statistics.median_low(v) if v else None

    dom = {}
    for g in DOMAIN_GROUPS:
        ps = [p for p in papers if p["group"] == g]
        if not ps:
            continue
        dom[g] = {
            "papers": len(ps), "since_2024": sum(1 for p in ps if p["year"] >= 2024),
            "document": share(ps, "GRANULARITY", lambda v: v[0] in ("Document", "CrossDocument", "Both")),
            "full_manual": share(ps, "MANUAL_ANNOTATION", lambda v: v[0] == "Full"),
            "distant": share(ps, "SUPERVISION_SOURCE", lambda v: "DistantSupervision" in v),
            "kb_aligned": share(ps, "KB_SOURCE", lambda v: bool(set(v) - {"None"})),
            "grounded": share(ps, "OBJECT_GROUNDING", lambda v: v[0] in ("IRI", "KBID", "LabelLinked")),
            "non_english": share(ps, "LANG", lambda v: v != ["English"]),
            "median_rel_types": med(ps, "NB_REL_TYPE"), "median_triples": med(ps, "NB_TRIPLES"),
            "median_docs": med(ps, "NB_DOC"),
            "adoption_total": sum(p["adoption"] for p in ps),
            "adoption_median": statistics.median([p["adoption"] for p in ps]),
            "adopted": sum(1 for p in ps if p["adoption"] > 0),
        }
    stats["by_domain"] = dom

    # temporal: first version vs added
    tmp = {}
    for o in ("first version", "added"):
        ps = [p for p in papers if p["origin"] == o]
        tmp[o] = {
            "papers": len(ps),
            "document": share(ps, "GRANULARITY", lambda v: v[0] in ("Document", "CrossDocument", "Both")),
            "non_english": share(ps, "LANG", lambda v: v != ["English"]),
            "full_manual": share(ps, "MANUAL_ANNOTATION", lambda v: v[0] == "Full"),
            "distant": share(ps, "SUPERVISION_SOURCE", lambda v: "DistantSupervision" in v),
            "model_or_synthetic": share(ps, "SUPERVISION_SOURCE", lambda v: bool({"ModelPredicted", "Synthetic"} & set(v))),
            "llm_in_construction": share(ps, "PTM", lambda v: any(x.startswith(("GPT", "LLaMA", "Llama", "Vicuna", "Claude", "Gemini", "Qwen", "Mistral")) for x in v)),
            "encyclopedic_or_news": share(ps, "DOMAIN", lambda v: bool({"Encyclopedic", "News"} & set(v))),
            "domains": cnt(ps, "DOMAIN"),
        }
    stats["by_origin"] = tmp

    # adoption
    adopted = sorted(papers, key=lambda p: -p["adoption"])
    stats["adoption"] = {
        "eval_papers": eval_papers, "adopted": sum(1 for p in papers if p["adoption"] > 0),
        "top10_share": round(sum(p["adoption"] for p in adopted[:10]) / max(1, sum(p["adoption"] for p in papers)), 3),
        "total_uses": sum(p["adoption"] for p in papers),
        "top": [(p["label"], p["year"], p["adoption"]) for p in adopted[:15]],
        "unversioned": unversioned,
        "never_used_first_version": sum(1 for p in papers if p["origin"] == "first version" and p["adoption"] == 0),
        "never_used_added": sum(1 for p in papers if p["origin"] == "added" and p["adoption"] == 0),
        "versions": {lbl: next((p["adoption"] for p in papers if p["key"] == kk), None) for lbl, kk in
                     [("TACRED", "BKLQPADW"), ("TACREV", "N2ISBFCQ"), ("Re-TACRED", "3AUKE7AX"),
                      ("DocRED", "IN5FIFNL"), ("Re-DocRED", "AE3RJI3K"), ("FewRel", "92VHKRN6"),
                      ("FewRel 2.0", "MFJDJ7BI"), ("NYT10", "RB9PWJB9"), ("NYT-H", "459ER59H")]},
    }
    # original vs corrected version, among the papers published after the correction
    pairs = []
    for o_lbl, o_key, c_lbl, c_key, y in VERSION_PAIRS:
        after = lambda kk: {u for u in users.get(kk, ()) if (user_year.get(u) or 0) > y}
        o, c = after(o_key), after(c_key)
        pairs.append({"original": o_lbl, "corrected": c_lbl, "correction_year": y,
                      "papers_after": sum(1 for u, yy in user_year.items() if (yy or 0) > y),
                      "original_only": len(o - c), "corrected_only": len(c - o), "both": len(o & c)})
    stats["version_pairs_after_correction"] = pairs
    # characteristics associated with adoption (pre-2024 datasets only, to limit the age effect)
    old = [p for p in papers if p["year"] < 2024]

    def adopt_by(pred, d):
        a = [p["adoption"] for p in old if p[d] and pred(p[d])]
        b = [p["adoption"] for p in old if p[d] and not pred(p[d])]
        return {"with": [len(a), statistics.median(a) if a else None, round(statistics.mean(a), 1) if a else None],
                "without": [len(b), statistics.median(b) if b else None, round(statistics.mean(b), 1) if b else None]}

    stats["adoption_factors_pre2024"] = {
        "full_manual": adopt_by(lambda v: v[0] == "Full", "MANUAL_ANNOTATION"),
        "document": adopt_by(lambda v: v[0] in ("Document", "CrossDocument", "Both"), "GRANULARITY"),
        "english_only": adopt_by(lambda v: v == ["English"], "LANG"),
        "encyclopedic_or_news": adopt_by(lambda v: bool({"Encyclopedic", "News"} & set(v)), "DOMAIN"),
        "rel_types_ge_1e2": adopt_by(lambda v: v[0] >= 2, "NB_REL_TYPE"),
        "triples_ge_1e5": adopt_by(lambda v: v[0] >= 5, "NB_TRIPLES"),
        "distant": adopt_by(lambda v: "DistantSupervision" in v, "SUPERVISION_SOURCE"),
    }
    stats["coverage_note"] = {
        "not_coded": [p["title"] for p in papers if p["codes_from"] == "not coded"],
        "v6_migrated": [p["label"] for p in papers if p["codes_from"] == "V6 migrated"],
        "no_cite_key": [p["title"] for p in papers if not p["cite"]],
    }

    # ---------- outputs ----------
    cols = ["key", "label", "year", "origin", "codes_from", "group", "cite", "adoption", "citations", "title"] + DIMS + ["TASK_raw"]
    with (OUT / "dataset_papers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for p in sorted(papers, key=lambda p: (p["group"], p["year"], p["label"])):
            w.writerow({c: ("|".join(map(str, p[c])) if isinstance(p[c], list) else p[c]) for c in cols})
    with (OUT / "adoption.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["label", "year", "group", "origin", "model_benchmark_papers_evaluating"])
        for p in adopted:
            w.writerow([p["label"], p["year"], p["group"], p["origin"], p["adoption"]])
    stats["source"] = {"inputs": SOURCE, "release_only_kept": RELEASE_ONLY}
    (OUT / "dataset_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False, default=list), encoding="utf-8")
    write_tables(papers, dom)
    print(json.dumps(stats, indent=1, ensure_ascii=False, default=list))


def esc(t: str) -> str:
    return str(t).replace("&", r"\&").replace("_", r"\_").replace("%", r"\%").replace("#", r"\#").replace("$", r"\$")


def p10(b) -> str:
    return "" if b is None else (f"$10^{{{b:g}}}$" if float(b).is_integer() else f"$10^{{{b:g}}}$")


def pct(x) -> str:
    a, b = x
    return f"{a}/{b}" if b else "--"


def write_tables(papers, dom) -> None:
    G = r"\textcolor{green!50!black}"
    # domain comparison
    rows = [("Dataset papers", lambda d: str(d["papers"])),
            ("published since 2024", lambda d: str(d["since_2024"])),
            ("document-level (or both)", lambda d: pct(d["document"])),
            ("not English only", lambda d: pct(d["non_english"])),
            ("fully manual annotation", lambda d: pct(d["full_manual"])),
            ("distant supervision", lambda d: pct(d["distant"])),
            ("aligned with a KB", lambda d: pct(d["kb_aligned"])),
            ("entities grounded in a KB", lambda d: pct(d["grounded"])),
            ("median nb.\\ relation types", lambda d: p10(d["median_rel_types"])),
            ("median nb.\\ triples", lambda d: p10(d["median_triples"])),
            ("adopted by $\\geq 1$ model/benchmark paper", lambda d: f"{d['adopted']}/{d['papers']}"),
            ("model/benchmark papers using them", lambda d: str(d["adoption_total"]))]
    groups = [g for g in DOMAIN_GROUPS if g in dom]
    lines = ["% Generated by supplementary_files/dataset_analysis/01_dataset_analysis.py -- do not edit by hand.",
             r"\begin{table}[ht!]", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\caption{" + G + r"{Dataset papers of the revised release compared by domain of their text (V7 codes; "
             r"a paper with two domains is counted in the first of Encyclopedic, News, Biomedical, Scientific). "
             r"$a/b$: $a$ papers among the $b$ coded on the dimension. Grounding: entities given as IRIs, KB "
             r"identifiers or labels linked one-to-one to a KB. Sizes are orders of magnitude. Adoption: model and "
             r"benchmark papers of the release that report results on the dataset (explicit name).}}",
             r"\label{tab:dataset_domains}", r"\begin{tabular}{l" + "c" * len(groups) + "}", r"\toprule",
             " & " + " & ".join(rf"\textbf{{{g}}}" for g in groups) + r" \\", r"\midrule"]
    for name, f in rows:
        lines.append(name + " & " + " & ".join(f(dom[g]) for g in groups) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    (OUT / "tab_dataset_domains.tex").write_text("\n".join(lines), encoding="utf-8")

    # per-domain detail tables
    tick = r"\checkmark"
    abbr_lang = {"English": "EN", "Chinese": "ZH", "Arabic": "AR", "Spanish": "ES", "French": "FR", "German": "DE",
                 "Japanese": "JA", "Italian": "IT", "Russian": "RU", "Portuguese": "PT", "Dutch": "NL", "Multi": "Multi"}
    abbr_src = {"Wikipedia": "WP", "Wikidata": "WD", "DBpedia": "DBP", "Freebase": "FB", "YAGO": "YAGO", "PubMed": "PM",
                "NYT": "NYT", "Reuters": "Reuters", "LDC": "LDC", "Web": "Web", "MeSH": "MeSH", "UMLS": "UMLS",
                "DiffbotKG": "Diffbot", "DeutscheWelle": "DW", "Other": "Other", "Twitter": "Tw", "TextBook": "Book"}
    abbr_sup = {"Manual": "Man", "DistantSupervision": "DS", "Synthetic": "Syn", "Crowdsourced": "Crowd", "ModelPredicted": "Model"}
    abbr_man = {"Full": "Full", "Partial": "Part.", "0": "--"}
    abbr_gr = {"IRI": "IRI", "KBID": "ID", "LabelLinked": "Label", "String": "Str"}
    abbr_dt = {"String": "S", "Date": "D", "Number": "N", "Quantity": "Q", "Boolean": "B", "None": "--"}
    gran = {"Sentence": "Sent", "Document": "Doc", "CrossDocument": "XDoc", "Both": "S+D"}
    groups_tbl = [("Encyclopedic", ["Encyclopedic"]), ("News", ["News"]),
                  ("BioSci", ["Biomedical", "Scientific"]), ("Other", ["Other", "Not coded"])]
    caption = {"Encyclopedic": "encyclopedic dataset papers", "News": "news dataset papers",
               "BioSci": "biomedical and scientific dataset papers", "Other": "dataset papers of other domains, or whose domain is not yet coded"}
    for name, gs in groups_tbl:
        ps = sorted([p for p in papers if p["group"] in gs], key=lambda p: (p["year"], p["label"].lower()))
        L = ["% Generated by supplementary_files/dataset_analysis/01_dataset_analysis.py -- do not edit by hand.",
             r"\begin{table*}[ht!]", r"\centering", r"\scriptsize", r"\setlength{\tabcolsep}{2pt}",
             r"\caption{" + G + "{Details of the " + caption[name] + r" of the revised release (V7 codes). "
             r"Tasks after the subsumption rule RE $\Rightarrow$ RC $\Rightarrow$ RI; + other tasks (e.g.\ event "
             r"extraction, graph-to-text). Gran.: Sent sentence, Doc document, XDoc cross-document, S+D both. "
             r"Sources: WP Wikipedia, WD Wikidata, DBP DBpedia, FB Freebase, PM PubMed, DW Deutsche Welle. "
             r"Superv.: Man manual, DS distant supervision, Syn synthetic, Crowd crowdsourced, Model model-predicted. "
             r"Ground.: entity grounding (IRI, ID KB identifier, Label linked label, Str string). Types: literal "
             r"objects (S string, D date, N number, Q quantity). Sizes: orders of magnitude of relation types and "
             r"triples. Used: model and benchmark papers of the release reporting results on it. "
             r"$\ast$: V6 codes migrated to V7 (codes missing from the release). Empty cell: not coded yet; "
             r"NS: not stated in the paper.}}",
             r"\label{tab:datasets_" + name.lower() + "}", r"\resizebox{\textwidth}{!}{",
             r"\begin{tabular}{|c|l|" + "c" * len(TASKS) + r"c|c|c|c|c|c|c|c|c|c|c|r|}", r"\hline",
             r"\textbf{Year} & \textbf{Dataset} & " + " & ".join(rf"\textbf{{{t}}}" for t in TASKS) +
             r" & \textbf{+} & \textbf{Gran.} & \textbf{Lang} & \textbf{Text} & \textbf{KB} & \textbf{Superv.} & "
             r"\textbf{Manual} & \textbf{Ground.} & \textbf{Types} & \textbf{Rel.} & \textbf{Triples} & \textbf{Used} \\",
             r"\hline"]
        for p in ps:
            def j(d, ab):
                if not p[d]:
                    return "NS" if p.get(d + "_ns") else ""
                return ", ".join(ab.get(v, v) for v in p[d][:3]) + ("\\ldots" if len(p[d]) > 3 else "")
            label = esc(p["label"]) + (f"~\\cite{{{p['cite']}}}" if p["cite"] else "") + (r"$^\ast$" if p["codes_from"] == "V6 migrated" else "")
            langs = p["LANG"]
            lang = ("Multi" if "Multi" in langs or len(langs) > 3 else ", ".join(abbr_lang.get(x, x[:2].upper()) for x in langs)) if langs else ("NS" if p["LANG_ns"] else "")
            cells = [str(p["year"]), label] + [tick if t in p["TASK"] else "" for t in TASKS]
            cells += [tick if [x for x in p["TASK"] if x not in TASKS] else "",
                      gran.get(p["GRANULARITY"][0], p["GRANULARITY"][0]) if p["GRANULARITY"] else ("NS" if p["GRANULARITY_ns"] else ""),
                      lang, j("TEXT_SOURCE", abbr_src), j("KB_SOURCE", abbr_src), j("SUPERVISION_SOURCE", abbr_sup),
                      j("MANUAL_ANNOTATION", abbr_man), j("OBJECT_GROUNDING", abbr_gr), j("DATATYPE_PROP", abbr_dt),
                      p10(p["NB_REL_TYPE"][0]) if p["NB_REL_TYPE"] else ("NS" if p["NB_REL_TYPE_ns"] else ""),
                      p10(p["NB_TRIPLES"][0]) if p["NB_TRIPLES"] else ("NS" if p["NB_TRIPLES_ns"] else ""),
                      str(p["adoption"]) if p["adoption"] else ""]
            if p["codes_from"] == "not coded":
                cells = cells[:2] + [r"\multicolumn{" + str(len(cells) - 3) + r"}{c|}{\textit{not yet coded}}", cells[-1]]
            L.append(" & ".join(cells) + r" \\")
        L += [r"\hline", r"\end{tabular}}", r"\end{table*}", ""]
        (OUT / f"tab_datasets_{name.lower()}.tex").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
