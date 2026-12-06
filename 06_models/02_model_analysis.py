"""Model papers of the snapshot: statistics of Sections 6.1-6.6 (codes only, no scores).

    python 02_model_analysis.py          -> outputs/model_stats.json, outputs/model_papers.csv

Model papers = papers of the Model or Method collection (types from codes.py). Counts are absolute
numbers among the papers coded on each dimension (V7 codes, '?' and model proposals ignored).
Dataset names (DATASET_TRAIN / DATASET_EVAL) are normalised to canonical benchmark names; versions
are kept apart (TACRED / TACREV / Re-TACRED) and generic names (NYT, ACE) are counted as such.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from codes import get, k, load_papers

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)

DS_ALIAS = {  # normalised name -> canonical
    "tacred": "TACRED", "tacrev": "TACREV", "tacredrevisited": "TACREV", "retacred": "Re-TACRED",
    "docred": "DocRED", "redocred": "Re-DocRED", "revisiteddocred": "Re-DocRED",
    "fewrel": "FewRel", "fewrel1": "FewRel", "fewrel10": "FewRel", "fewrel2": "FewRel 2.0", "fewrel20": "FewRel 2.0",
    "nyt": "NYT", "nyt10": "NYT10", "nyt10d": "NYT10", "nyt11": "NYT11", "nyt24": "NYT24", "nytmulti": "NYT24",
    "nyt29": "NYT29", "nytfb": "NYT-FB", "nyth": "NYT-H",
    "ace": "ACE", "ace2004": "ACE2004", "ace04": "ACE2004", "ace2005": "ACE2005", "ace05": "ACE2005",
    "semeval2010task8": "SemEval-2010 T8", "semeval2010": "SemEval-2010 T8", "semeval2010t8": "SemEval-2010 T8",
    "webnlg": "WebNLG", "webnlg2017": "WebNLG", "webnlg2020": "WebNLG+ 2020", "conll04": "CoNLL04", "conll2004": "CoNLL04",
    "scierc": "SciERC", "ade": "ADE", "cdr": "CDR", "bc5cdr": "CDR", "gda": "GDA", "chemprot": "ChemProt",
    "ddi": "DDI", "ddi2013": "DDI", "biored": "BioRED", "dwie": "DWIE", "wikizsl": "WikiZSL", "wiki80": "Wiki80",
    "rebel": "REBEL", "redfm": "REDFM", "sredfm": "REDFM", "trex": "T-REx", "kbp37": "KBP37", "matres": "MATRES",
    "hieve": "HiEve", "mnre": "MNRE", "dialogre": "DialogRE", "hyperred": "HyperRED", "crossre": "CrossRE",
    "genia": "GENIA", "conll03": "CoNLL03", "conll2003": "CoNLL03", "wikihop": "WikiHop", "codred": "CodRED",
    "gds": "GDS", "googlere": "GoogleRE", "synthie": "SynthIE", "wikinre": "Wiki-NRE", "tekgen": "TEKGEN",
    "semeval2018": "SemEval-2018 T7", "semeval2018task7": "SemEval-2018 T7", "maven": "MAVEN-ERE", "mavenere": "MAVEN-ERE",
    "tackbp": "TAC-KBP", "tackbp2015": "TAC-KBP", "kbp": "TAC-KBP", "fsltacred": "FS-TACRED", "fewshottacred": "FS-TACRED",
}
TEXT_COMP = ["CNN", "PCNN", "RNN", "LSTM", "BiLSTM", "GRU", "Attention", "CRF", "PointerNetwork", "UNet", "MLPHead"]
GRAPH_COMP = ["GCN", "RGCN", "GAT", "GraphTransformer"]
REPR_COMP = ["EntityMarkers", "EntityEmbedding", "RelationEmbedding", "CharEmbedding", "PositionEmbedding"]
OTHER_COMP = ["GAN", "SiameseNetwork", "PrototypeNetwork", "RuleSystem", "SVM", "KNN"]
LLM_PTM = re.compile(r"^(gpt|llama|vicuna|mistral|qwen|claude|gemini|flan|deepseek|chatgpt|glm|falcon|opt|bloom|t0|phi)", re.I)
BIO_PTM = {"BioBERT", "PubMedBERT", "SciBERT", "BioBART", "SciFive", "BioLinkBERT", "BlueBERT", "ClinicalBERT"}


def ds(name: str) -> str:
    n = k(name)
    return DS_ALIAS.get(n, name)


def share(papers, dim, pred):
    c = [p for p in papers if get(p, dim)]
    return [sum(1 for p in c if pred(get(p, dim))), len(c)]


def main() -> None:
    P = load_papers()
    M = [p for p in P if "models" in p["types"]]
    D = [p for p in P if "datasets" in p["types"]]
    cnt = lambda ps, dim: Counter(v for p in ps for v in get(p, dim))
    n_coded = lambda dim: sum(1 for p in M if get(p, dim))
    S = {"models": len(M), "years": dict(sorted(Counter(p["year"] for p in M if p["year"]).items())),
         "since_2024": sum(1 for p in M if (p["year"] or 0) >= 2024),
         "first_version_era": sum(1 for p in M if (p["year"] or 0) <= 2023)}

    # 6.1 granularity, language
    g = Counter(get(p, "GRANULARITY")[0] for p in M if get(p, "GRANULARITY"))
    S["granularity"] = {"coded": sum(g.values()), **g}
    L = [p for p in M if get(p, "LANG")]
    S["lang"] = {"coded": len(L), "english_only": sum(1 for p in L if get(p, "LANG") == ["English"]),
                 "english_plus": sum(1 for p in L if "English" in get(p, "LANG") and len(get(p, "LANG")) > 1),
                 "no_english": sum(1 for p in L if "English" not in get(p, "LANG")), "values": cnt(L, "LANG")}

    # 6.1 datasets: training vs evaluation
    tr = {p["key"]: {ds(x) for x in get(p, "DATASET_TRAIN") if k(x) not in ("none", "na")} for p in M}
    ev = {p["key"]: {ds(x) for x in get(p, "DATASET_EVAL") if k(x) not in ("none", "na")} for p in M}
    both = [p for p in M if tr[p["key"]] or ev[p["key"]]]
    ev_c, tr_c = Counter(x for v in ev.values() for x in v), Counter(x for v in tr.values() for x in v)
    S["datasets"] = {
        "papers_with_eval": sum(1 for v in ev.values() if v), "papers_with_train": sum(1 for v in tr.values() if v),
        "distinct_eval": len(ev_c), "distinct_train": len(tr_c), "distinct_any": len(set(ev_c) | set(tr_c)),
        "top_eval": ev_c.most_common(20), "top_train": tr_c.most_common(15),
        "eval_without_training_on_it": sum(1 for p in M if ev[p["key"]] and tr[p["key"]] and ev[p["key"]] - tr[p["key"]]),
        "train_not_evaluated": sum(1 for p in M if tr[p["key"]] - ev[p["key"]]),
        "eval_only_never_train": sorted(x for x in ev_c if x not in tr_c and ev_c[x] >= 2),
        "train_only_never_eval": sorted(x for x in tr_c if x not in ev_c and tr_c[x] >= 2),
        "single_eval_dataset": sum(1 for v in ev.values() if len(v) == 1),
        "median_eval_datasets": sorted(len(v) for v in ev.values() if v)[len([v for v in ev.values() if v]) // 2],
    }
    top5 = [x for x, _ in ev_c.most_common(5)]
    S["datasets"]["papers_using_a_top5"] = sum(1 for v in ev.values() if v & set(top5))
    S["datasets"]["unversioned_nyt_ace"] = {"NYT": ev_c.get("NYT", 0), "ACE": ev_c.get("ACE", 0)}
    created = [p for p in M if [x for x in get(p, "DATASET_CREATED") if k(x) not in ("none", "na", "nsp")]]
    S["datasets"]["models_creating_dataset"] = len(created)
    S["datasets"]["models_also_dataset_papers"] = sum(1 for p in M if "datasets" in p["types"])

    # relation-type diversity of the evaluation datasets (via the dataset papers' NB_REL_TYPE)
    rel = {}
    for d in D:
        b = get(d, "NB_REL_TYPE")
        if not b:
            continue
        for name in [d["label"]] + get(d, "DATASET_CREATED"):
            rel.setdefault(ds(name), b[0])
    div = Counter()
    for p in M:
        bins = [rel[x] for x in ev[p["key"]] if x in rel]
        if bins:
            div[max(bins)] += 1
    S["relation_diversity_max_bin"] = dict(sorted(div.items()))
    S["relation_diversity_models"] = sum(div.values())
    S["relation_types_of_top_eval"] = {x: rel.get(x) for x, _ in ev_c.most_common(15)}

    # 6.2 tasks
    T = [p for p in M if get(p, "TASK")]
    tc = cnt(T, "TASK")
    S["tasks"] = {"coded": len(T), "counts": tc, "raw": Counter(v for p in T for v in p["TASK_raw"]),
                  "RC_only": sum(1 for p in T if "RC" in get(p, "TASK") and "RE" not in get(p, "TASK")),
                  "RE": tc.get("RE", 0), "RE_with_NER": sum(1 for p in T if {"RE", "NER"} <= set(get(p, "TASK")))}
    bt = defaultdict(Counter)
    for p in M:
        t = get(p, "TASK")
        kind = "RE" if "RE" in t else "RC" if "RC" in t else "other"
        for b in get(p, "BACKBONE_FAMILY"):
            bt[b][kind] += 1
    S["backbone_x_task"] = {b: dict(c) for b, c in bt.items()}

    # 6.3 inputs
    S["inputs"] = {"coded": n_coded("INPUT"), "counts": cnt(M, "INPUT"),
                   "gold_entities": share(M, "INPUT", lambda v: "GoldEntities" in v),
                   "multimodal": share(M, "INPUT", lambda v: "Image" in v or "HTML" in v)}

    # 6.4 architectures
    by_year = defaultdict(Counter)
    for p in M:
        for b in get(p, "BACKBONE_FAMILY"):
            if p["year"]:
                by_year[p["year"]][b] += 1
    S["backbone"] = {"coded": n_coded("BACKBONE_FAMILY"), "counts": cnt(M, "BACKBONE_FAMILY"),
                     "by_year": {y: dict(c) for y, c in sorted(by_year.items())}}
    y19 = [p for p in M if p["year"] == 2019 and get(p, "BACKBONE_FAMILY")]
    S["backbone"]["2019_transformer"] = [sum(1 for p in y19 if set(get(p, "BACKBONE_FAMILY")) - {"NonTransformer"}), len(y19)]
    comp = cnt(M, "ARCHI_COMPONENT")
    S["components"] = {"coded": n_coded("ARCHI_COMPONENT"), "distinct": len(comp), "counts": comp,
                       "text": {c: comp.get(c, 0) for c in TEXT_COMP}, "graph": {c: comp.get(c, 0) for c in GRAPH_COMP},
                       "representation": {c: comp.get(c, 0) for c in REPR_COMP}, "other": {c: comp.get(c, 0) for c in OTHER_COMP},
                       "papers_text": share(M, "ARCHI_COMPONENT", lambda v: bool(set(v) & set(TEXT_COMP))),
                       "papers_graph": share(M, "ARCHI_COMPONENT", lambda v: bool(set(v) & set(GRAPH_COMP)))}
    comp_year = defaultdict(Counter)
    for p in M:
        for c in get(p, "ARCHI_COMPONENT"):
            grp = "text" if c in TEXT_COMP else "graph" if c in GRAPH_COMP else "repr" if c in REPR_COMP else "other"
            if p["year"]:
                comp_year["≤2020" if p["year"] <= 2020 else "2021–23" if p["year"] <= 2023 else "2024–26"][(grp, c)] += 1
    S["components_by_period"] = {k_: {f"{g}:{c}": n for (g, c), n in v.most_common()} for k_, v in comp_year.items()}
    ptm = cnt(M, "PTM")
    S["ptm"] = {"coded": n_coded("PTM"), "top": ptm.most_common(30), "distinct": len(ptm),
                "llm_papers": sum(1 for p in M if any(LLM_PTM.match(x) for x in get(p, "PTM"))),
                "domain_ptm_papers": sum(1 for p in M if set(get(p, "PTM")) & BIO_PTM)}
    role_year = defaultdict(Counter)
    for p in M:
        for r in get(p, "LLM_ROLE"):
            if p["year"]:
                role_year["≤2023" if p["year"] <= 2023 else "2024–26"][r] += 1
    S["llm_role"] = {"coded": n_coded("LLM_ROLE"), "counts": cnt(M, "LLM_ROLE"),
                     "by_period": {k_: dict(v) for k_, v in role_year.items()},
                     "extractor_first_year": min((p["year"] for p in M if "Extractor" in get(p, "LLM_ROLE") and p["year"]), default=None),
                     "decoder_only_extractors": sum(1 for p in M if "DecoderOnly" in get(p, "BACKBONE_FAMILY") and "Extractor" in get(p, "LLM_ROLE"))}
    # encoder-only papers doing end-to-end RE (R2 MIS2)
    enc_re = [p["label"] for p in M if get(p, "BACKBONE_FAMILY") == ["EncoderOnly"] and "RE" in get(p, "TASK")]
    S["encoder_only_end_to_end"] = {"n": len(enc_re), "examples": enc_re[:15]}

    # 6.5 adaptation
    S["training_regime"] = {"coded": n_coded("TRAINING_REGIME"), "counts": cnt(M, "TRAINING_REGIME")}
    S["eval_setting"] = {"coded": n_coded("EVAL_SETTING"), "counts": cnt(M, "EVAL_SETTING")}
    S["loss_update"] = share(M, "LOSS_UPDATE", lambda v: "1" in v)
    S["negative_examples"] = {"coded": n_coded("NEGATIVE_EXAMPLES"), "counts": cnt(M, "NEGATIVE_EXAMPLES")}
    S["supervision"] = {"coded": n_coded("SUPERVISION_SOURCE"), "counts": cnt(M, "SUPERVISION_SOURCE")}
    S["synthetic_or_llm_data"] = sum(1 for p in M if {"Synthetic", "ModelPredicted"} & set(get(p, "SUPERVISION_SOURCE"))
                                     or "DataGenerator" in get(p, "LLM_ROLE"))
    reg_year = defaultdict(Counter)
    for p in M:
        for r in get(p, "TRAINING_REGIME") + get(p, "EVAL_SETTING"):
            if p["year"]:
                reg_year["≤2023" if p["year"] <= 2023 else "2024–26"][r] += 1
    S["regime_by_period"] = {k_: dict(v) for k_, v in reg_year.items()}
    # (d) dataset characteristics vs modelling strategies
    def with_(pred):
        return [p for p in M if pred(p)]
    doc = with_(lambda p: get(p, "GRANULARITY") and get(p, "GRANULARITY")[0] in ("Document", "Both", "CrossDocument"))
    sent = with_(lambda p: get(p, "GRANULARITY") == ["Sentence"])
    fs = with_(lambda p: {"FewShot", "ZeroShot"} & set(get(p, "EVAL_SETTING")))
    sup = with_(lambda p: get(p, "EVAL_SETTING") and not {"FewShot", "ZeroShot"} & set(get(p, "EVAL_SETTING")))
    dist = with_(lambda p: "DistantSupervision" in get(p, "SUPERVISION_SOURCE"))
    pct = lambda ps, f: [sum(1 for p in ps if f(p)), len(ps)]
    S["strategy_by_data"] = {
        "graph_components": {"document": pct(doc, lambda p: bool(set(get(p, "ARCHI_COMPONENT")) & set(GRAPH_COMP))),
                             "sentence": pct(sent, lambda p: bool(set(get(p, "ARCHI_COMPONENT")) & set(GRAPH_COMP)))},
        "prototype_or_contrastive": {"few/zero-shot": pct(fs, lambda p: "PrototypeNetwork" in get(p, "ARCHI_COMPONENT") or "ContrastiveTraining" in get(p, "TRAINING_REGIME")),
                                     "supervised": pct(sup, lambda p: "PrototypeNetwork" in get(p, "ARCHI_COMPONENT") or "ContrastiveTraining" in get(p, "TRAINING_REGIME"))},
        "relation_descriptions_input": {"few/zero-shot": pct(fs, lambda p: "RelationDescriptions" in get(p, "INPUT")),
                                        "supervised": pct(sup, lambda p: "RelationDescriptions" in get(p, "INPUT"))},
        "attention_pcnn_distant": {"distant": pct(dist, lambda p: bool({"Attention", "PCNN"} & set(get(p, "ARCHI_COMPONENT")))),
                                   "others": pct([p for p in M if get(p, "SUPERVISION_SOURCE") and p not in dist],
                                                 lambda p: bool({"Attention", "PCNN"} & set(get(p, "ARCHI_COMPONENT"))))},
    }
    bio = with_(lambda p: "Biomedical" in get(p, "DOMAIN") or "Scientific" in get(p, "DOMAIN"))
    S["domain_models"] = {"biomedical_or_scientific": len(bio),
                          "with_domain_ptm": sum(1 for p in bio if set(get(p, "PTM")) & BIO_PTM),
                          "general_with_domain_ptm": sum(1 for p in M if p not in bio and set(get(p, "PTM")) & BIO_PTM)}

    # 6.6 outputs
    lin = Counter()
    for p in M:
        for v in get(p, "LINEARISATION"):
            v2 = {"spo": "(s,p,o)", "s,p,o": "(s,p,o)"}.get(k(v), v)
            lin[{"(s,p,o)": "(s,p,o)", "<s,p,o>": "<s,p,o>", "p(s,o)": "p(s,o)"}.get(v2.lower(), v2)] += 1
    gen = [p for p in M if set(get(p, "BACKBONE_FAMILY")) & {"EncoderDecoder", "DecoderOnly"}]
    S["outputs"] = {
        "object_grounding": {"coded": n_coded("OBJECT_GROUNDING"), "counts": cnt(M, "OBJECT_GROUNDING")},
        "relation_grounding": {"coded": n_coded("RELATION_GROUNDING"), "counts": cnt(M, "RELATION_GROUNDING")},
        "datatype": {"coded": n_coded("DATATYPE_PROP"), "counts": cnt(M, "DATATYPE_PROP")},
        "linearisation": {"coded": n_coded("LINEARISATION"), "counts": dict(lin)},
        "linearisation_papers": {v: [p["label"] for p in M if any(k(x) == k(v) for x in get(p, "LINEARISATION"))] for v in lin},
        "factorised": share(M, "LINEARISATION_FACTORISED", lambda v: "1" in v),
        "decoding": {"coded": n_coded("DECODING"), "counts": cnt(M, "DECODING")},
        "constrained_kb": [p["label"] for p in M if "ConstrainedKB" in get(p, "DECODING")],
        "generative_papers": len(gen),
        "generative_with_linearisation_code": sum(1 for p in gen if get(p, "LINEARISATION")),
    }
    S["tanl_asp"] = {lab: {d: get(p, d) for d in ("TASK", "BACKBONE_FAMILY", "LINEARISATION", "DECODING", "PTM")}
                     for p in M for lab in [p["label"]] if re.search(r"paolini|tanl|structured prediction as|autoregressive structured|\basp\b|liu", p["title"].lower() + " " + lab.lower())}
    S["coverage"] = {d: n_coded(d) for d in ("TASK", "GRANULARITY", "LANG", "DATASET_TRAIN", "DATASET_EVAL", "INPUT",
                                             "BACKBONE_FAMILY", "ARCHI_COMPONENT", "PTM", "TRAINING_REGIME", "EVAL_SETTING",
                                             "LLM_ROLE", "LOSS_UPDATE", "NEGATIVE_EXAMPLES", "LINEARISATION", "DECODING",
                                             "OBJECT_GROUNDING", "RELATION_GROUNDING", "DATATYPE_PROP")}
    (OUT / "model_stats.json").write_text(json.dumps(S, indent=1, ensure_ascii=False, default=list), encoding="utf-8")
    with (OUT / "model_papers.csv").open("w", newline="", encoding="utf-8") as f:
        dims = list(S["coverage"]) + ["SUPERVISION_SOURCE", "DOMAIN", "DATASET_CREATED"]
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["key", "label", "year", "types"] + dims)
        for p in sorted(M, key=lambda p: (p["year"] or 0, p["label"])):
            w.writerow([p["key"], p["label"], p["year"], "+".join(p["types"])] + ["|".join(map(str, get(p, d))) for d in dims])
    print(json.dumps(S, indent=1, ensure_ascii=False, default=list)[:20000])


if __name__ == "__main__":
    main()
