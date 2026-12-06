"""Sensitivity of the main findings to the selection thresholds (reviewer comment MET4).

Two checks on the expert codes of the 2026-11-18 release:

1. Threshold sweep. The citation rule of the revision (C8) is relaxed or tightened: the
   findings are recomputed on the papers with at least k citations (Crossref cited-by count,
   or OpenCitations), for k in THRESHOLDS. In SciLEx the eligibility rules are reversible
   filters, so the same sweep can be run on the review itself (criteria.yml, rule C8).
2. Strict vs. light selection. The papers of the first version passed the strict impact
   filters IF1-IF5 (venue rank, citations per year, dataset reuse); the papers added by the
   revision passed the lighter rules C8-C9. The findings are compared between both subsets.

Findings (shares among the papers whose dimension is coded):
- English: LANG contains English            (all types)
- Sentence-level: GRANULARITY is Sentence only (datasets, benchmarks, models)
- Encoder-only: BACKBONE_FAMILY contains EncoderOnly (models)
- Code released: ARTEFACT_AVAILABILITY contains Code (datasets, benchmarks, models)
- Top-5 evaluation datasets of model papers (DATASET_EVAL), and their overlap with the
  top-5 of the whole release.

Outputs: outputs/sensitivity.csv; outputs/figures/fig_sensitivity.pdf/.png (matplotlib)
"""

from __future__ import annotations

import importlib.util
import re
import sys
from collections import Counter

from common import DATA, HERE, OUT, read_csv, write_csv

THRESHOLDS = [0, 2, 5, 10, 25, 50]
NO_VALUE = {"?", "nsp", "na", ""}
COLL = {"Model or Method": "models", "Dataset": "datasets", "Benchmark": "benchmarks",
        "Review or State of the art": "surveys"}

_spec = importlib.util.spec_from_file_location("v1rel", HERE / "07_v1_vs_release.py")
v1rel = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1rel)


def num(x: str) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


# --source live (default): the consolidated SciLEx review (../00_corpus/papers.csv), with the
# release's enrichment fields (OpenCitations) as in 10_corpus_overview.py;
# --source release: the release of 2026-11-18 (data/release_metadata.csv, data/release_tags.csv).
SOURCE = "release" if "--source=release" in sys.argv or sys.argv[-2:] == ["--source", "release"] else "live"


def _live_rows() -> tuple[dict, dict]:
    spec = importlib.util.spec_from_file_location("overview", HERE / "10_corpus_overview.py")
    ov = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, [sys.argv[0]]
    spec.loader.exec_module(ov)
    sys.argv = argv
    meta, tags = {}, {}
    for i, r in enumerate(ov.corpus_rows()):
        meta[i] = r
        tags[i] = [t for t in (r.get("tags") or "").split(";") if ":" in t]
        if not any(f"/ {label}" in r["zotero_collections"] for label in COLL):  # typed by PAPER_TYPE tags only
            r["zotero_collections"] = ";".join(f"Live / {label}" for label in COLL
                                               if f"PAPER_TYPE:{label}" in {t.strip() for t in tags[i]})
    return meta, tags


def load() -> list[dict]:
    if SOURCE == "live":
        meta, tags = _live_rows()
    else:
        meta = {r["zotero_key"]: r for r in read_csv("release_metadata.csv")}
        tags = {r["zotero_key"]: [t for t in r["tags"].split(";") if ":" in t] for r in read_csv("release_tags.csv")}
    v1 = v1rel.entries(DATA / "corpus_v1.bib")
    v1_dois = {e["doi"] for e in v1 if e["doi"]}
    v1_titles = {v1rel.title_key(e["title"]) for e in v1}
    papers = []
    for k, m in meta.items():
        codes = {}
        for t in tags.get(k, []):
            dim, v = t.split(":", 1)
            if "-AUTO" in dim or v.strip().casefold() in NO_VALUE:
                continue
            codes.setdefault(dim, set()).add(v.strip())
        cits = [c for c in (num(m["crossref_cited_by"]), num(m["oc_citing"])) if c == c]
        doi = (m["DOI"] or "").lower()
        papers.append({
            "types": {t for label, t in COLL.items() if f"/ {label}" in m["zotero_collections"]},
            "codes": codes,
            "citations": max(cits) if cits else None,
            "origin": "first version" if (doi and doi in v1_dois) or v1rel.title_key(m["title"]) in v1_titles else "added",
        })
    return papers


def share(papers, types, dim, test) -> tuple[float, int]:
    coded = [p for p in papers if p["types"] & types and dim in p["codes"]]
    if not coded:
        return float("nan"), 0
    return sum(test(p["codes"][dim]) for p in coded) / len(coded), len(coded)


def findings(papers: list[dict]) -> dict:
    out = {}
    out["English"] = share(papers, {"surveys", "datasets", "benchmarks", "models"}, "LANG",
                           lambda v: any(x.casefold() == "english" for x in v))
    out["Sentence-level only"] = share(papers, {"datasets", "benchmarks", "models"}, "GRANULARITY",
                                       lambda v: {x.casefold() for x in v} == {"sentence"})
    out["Encoder-only backbone"] = share(papers, {"models"}, "BACKBONE_FAMILY",
                                         lambda v: any(x.casefold() == "encoderonly" for x in v))
    out["Code released"] = share(papers, {"datasets", "benchmarks", "models"}, "ARTEFACT_AVAILABILITY",
                                 lambda v: any(x.casefold() == "code" for x in v))
    ds = Counter(x for p in papers if "models" in p["types"] for x in p["codes"].get("DATASET_EVAL", ()))
    out["top5"] = [d for d, _ in ds.most_common(5)]
    return out


def main() -> None:
    papers = load()
    with_cits = [p for p in papers if p["citations"] is not None]
    print(f"{len(papers)} papers, {len(with_cits)} with a citation count")
    ref = findings(papers)
    rows, sweep, split = [], {}, {}
    for k in THRESHOLDS:
        sub = [p for p in papers if p["citations"] is None or p["citations"] >= k]  # missing count: kept, as rule C8
        f = findings(sub)
        sweep[k] = (len(sub), f)
        for name, (v, n) in ((n_, f[n_]) for n_ in f if n_ != "top5"):
            rows.append({"check": "citation threshold", "subset": f">= {k} citations", "papers": len(sub),
                         "finding": name, "value": round(v, 3), "coded": n})
        rows.append({"check": "citation threshold", "subset": f">= {k} citations", "papers": len(sub),
                     "finding": "top-5 evaluation datasets", "value": "; ".join(f["top5"]),
                     "coded": len(set(f["top5"]) & set(ref["top5"]))})
    for o in ("first version", "added"):
        sub = [p for p in papers if p["origin"] == o]
        f = findings(sub)
        split[o] = (len(sub), f)
        for name, (v, n) in ((n_, f[n_]) for n_ in f if n_ != "top5"):
            rows.append({"check": "strict vs light selection", "subset": o, "papers": len(sub),
                         "finding": name, "value": round(v, 3), "coded": n})
        rows.append({"check": "strict vs light selection", "subset": o, "papers": len(sub),
                     "finding": "top-5 evaluation datasets", "value": "; ".join(f["top5"]),
                     "coded": len(set(f["top5"]) & set(ref["top5"]))})
    write_csv("sensitivity.csv", rows)
    for r in rows:
        print(f"{r['check']:26} {r['subset']:18} {r['papers']:4}  {r['finding']:28} {r['value']}  (n={r['coded']})")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
        import figstyle; figstyle.apply()
    except ImportError:
        print("matplotlib not installed: figure skipped")
        return
    plt.rcParams.update({"font.size": 11})
    names = ["English", "Sentence-level only", "Encoder-only backbone", "Code released"]
    colors = ["#E07B00", "#5E5852", "#D9A900", "#7D6200"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4), gridspec_kw={"width_ratios": [1.5, 1], "wspace": 0.6})
    xs = list(range(len(THRESHOLDS)))
    for name, c in zip(names, colors):
        a1.plot(xs, [100 * sweep[k][1][name][0] for k in THRESHOLDS], marker="o", color=c, label=name)
    a1.set_xticks(xs)
    a1.set_xticklabels([f"≥{k}\n(n={sweep[k][0]})" for k in THRESHOLDS], fontsize=9)
    a1.set_xlabel("Minimum number of citations (papers kept)")
    a1.set_ylabel("Share of coded papers (%)")
    a1.set_ylim(0, 100)
    a1.set_title("(a) Relaxing / tightening the citation rule")
    top_overlap = [len(set(sweep[k][1]["top5"]) & set(ref["top5"])) for k in THRESHOLDS]
    for x, o in zip(xs, top_overlap):
        a1.text(x, 3, f"top-5: {o}/5", ha="center", fontsize=8, color="#5E5852")
    w = 0.38
    for i, (o, c) in enumerate([("first version", "#5E5852"), ("added", "#E07B00")]):
        vals = [100 * split[o][1][n][0] for n in names]
        a2.barh([y + (i - 0.5) * w for y in range(len(names))], vals, height=w, color=c,
                label=f"{'First version (strict IF1–IF5)' if o == 'first version' else 'Added (light C8–C9)'}, n={split[o][0]}")
    a2.set_yticks(range(len(names)))
    a2.set_yticklabels(names)
    a2.invert_yaxis()
    a2.set_xlim(0, 100)
    a2.set_xlabel("Share of coded papers (%)")
    a2.set_title("(b) Strict vs. light selection")
    for a in (a1, a2):
        a.spines[["top", "right"]].set_visible(False)
    a1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.32), ncol=2, fontsize=9, frameon=False)
    a2.legend(loc="upper center", bbox_to_anchor=(0.4, -0.25), ncol=1, fontsize=9, frameon=False)
    fig.savefig(OUT / "figures" / "fig_sensitivity.pdf", bbox_inches="tight")
    fig.savefig(OUT / "figures" / "fig_sensitivity.png", dpi=200, bbox_inches="tight")
    print("wrote figures/fig_sensitivity")


if __name__ == "__main__":
    main()
