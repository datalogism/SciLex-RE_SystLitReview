"""Corpus overview of the revised release (Section 3.5): one figure per contribution type.

For the 385 papers of the 2026-11-18 release, split by origin (selected in the first version
vs. added by the revision) and by contribution type (the release's Zotero collections; a paper
in several collections counts in each):
  (a) publication year, (b) venue type, (c) referencing (DOI, citation data from Crossref or
  OpenCitations, PapersWithCode / Linked Papers With Code, code repository),
  (d) accessibility (normalised from the heterogeneous 'rights' field).

Statistics: outputs/corpus_overview.csv (stdlib only). Figures (matplotlib, optional):
outputs/figures/fig_overview_<type>.pdf/.png
"""

from __future__ import annotations

import csv
import importlib.util
import re
from collections import Counter, defaultdict

from common import DATA, HERE, OUT, read_csv, write_csv

TYPES = [("Model or Method", "models", "Model papers"), ("Dataset", "datasets", "Dataset papers"),
         ("Benchmark", "benchmarks", "Benchmark papers"), ("Review or State of the art", "surveys", "Surveys")]
VENUE = {"conferencePaper": "Conference", "journalArticle": "Journal", "preprint": "Preprint"}
ORIGINS = ["first version", "added"]

_spec = importlib.util.spec_from_file_location("v1rel", HERE / "07_v1_vs_release.py")
v1rel = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1rel)


def access(rights: str) -> str:
    r = rights.strip().lower()
    if r in ("", "na"):
        return "Unknown"
    if r in ("open_access", "true", "open") or "creativecommons" in r:
        return "Open"
    if r in ("partiallyopen", "false but accesible", "false but accessible"):
        return "Partially open"
    if r in ("close", "closed", "false", "restricted"):
        return "Closed"
    return "Publisher licence"  # licence URL of a publisher: access not stated


def year(date: str):
    m = re.search(r"(19|20)\d\d", date or "")
    return int(m.group(0)) if m else None


def filled(v: str) -> bool:
    return bool(v) and v.strip() not in ("NA", "nan", "")


def main() -> None:
    v1 = v1rel.entries(DATA / "corpus_v1.bib")
    v1_dois = {e["doi"] for e in v1 if e["doi"]}
    v1_titles = {v1rel.title_key(e["title"]) for e in v1}
    papers = []
    for r in read_csv("release_metadata.csv"):
        doi = (r["DOI"] or "").lower()
        origin = "first version" if (filled(doi) and doi in v1_dois) or v1rel.title_key(r["title"]) in v1_titles else "added"
        types = [t for label, t, _ in TYPES if f"/ {label}" in r["zotero_collections"]]
        papers.append({"origin": origin, "types": types, "year": year(r["date"]),
                       "venue": VENUE.get(r["itemType"], "Other"), "access": access(r["rights"]),
                       "doi": filled(r["DOI"]),
                       "cited": filled(r["crossref_cited_by"]) or (filled(r["oc_citing"]) and int(r["oc_citing"]) > 0),
                       "pwc": filled(r["pwc_url"]) or filled(r["lpwc_paper"]),
                       "code": filled(r["github_repo"]) or filled(r["code_repository"])})
    print("origin:", Counter(p["origin"] for p in papers))

    rows = []
    for _, t, title in TYPES:
        sub = [p for p in papers if t in p["types"]]
        for origin in ORIGINS + ["all"]:
            s = [p for p in sub if origin == "all" or p["origin"] == origin]
            n = len(s)
            if not n:
                continue
            years = [p["year"] for p in s if p["year"]]
            row = {"type": t, "origin": origin, "papers": n,
                   "year_min": min(years), "year_max": max(years),
                   "since_2024": sum(1 for y in years if y >= 2024)}
            for k in ("Conference", "Journal", "Preprint", "Other"):
                row[f"venue_{k}"] = sum(p["venue"] == k for p in s)
            for k in ("doi", "cited", "pwc", "code"):
                row[k] = sum(p[k] for p in s)
            for k in ("Open", "Partially open", "Closed", "Publisher licence", "Unknown"):
                row[f"access_{k}"] = sum(p["access"] == k for p in s)
            rows.append(row)
    write_csv("corpus_overview.csv", rows)
    for r in rows:
        if r["origin"] == "all":
            print(r)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: figures skipped")
        return
    plt.rcParams.update({"font.size": 11, "axes.titlesize": 11})
    FIG = OUT / "figures"
    FIG.mkdir(exist_ok=True)
    COL = {"first version": "#1a7a3a", "added": "#2c7fb8"}
    LAB = {"first version": "Selected in the first version", "added": "Added by the revision"}
    for _, t, title in TYPES:
        sub = [p for p in papers if t in p["types"]]
        fig, ax = plt.subplots(2, 2, figsize=(10, 6.4))
        # (a) year
        a = ax[0, 0]
        ys = sorted({p["year"] for p in sub if p["year"]})
        lo = min(y for y in ys if y >= 2010) if any(y >= 2010 for y in ys) else ys[0]
        bins = ["<" + str(lo)] + [str(y) for y in range(lo, max(ys) + 1)]
        key = lambda y: bins[0] if y < lo else str(y)
        bottom = [0] * len(bins)
        for o in ORIGINS:
            c = Counter(key(p["year"]) for p in sub if p["origin"] == o and p["year"])
            vals = [c[b] for b in bins]
            a.bar(range(len(bins)), vals, bottom=bottom, color=COL[o], label=LAB[o])
            bottom = [x + v for x, v in zip(bottom, vals)]
        a.set_xticks(range(len(bins)))
        a.set_xticklabels(bins, rotation=60, fontsize=8)
        a.set_ylabel("Papers")
        a.set_title("(a) Publication year")
        # (b) venue
        a = ax[0, 1]
        cats = ["Conference", "Journal", "Preprint", "Other"]
        left = [0] * len(cats)
        for o in ORIGINS:
            c = Counter(p["venue"] for p in sub if p["origin"] == o)
            vals = [c[k] for k in cats]
            a.barh(range(len(cats)), vals, left=left, color=COL[o])
            left = [x + v for x, v in zip(left, vals)]
        a.set_yticks(range(len(cats)))
        a.set_yticklabels(cats)
        a.invert_yaxis()
        a.set_xlabel("Papers")
        a.set_title("(b) Venue type")
        # (c) referencing, share of papers
        a = ax[1, 0]
        feats = [("doi", "DOI"), ("cited", "Citation data\n(Crossref / OpenCitations)"),
                 ("pwc", "PapersWithCode / LPWC"), ("code", "Code repository")]
        n = len(sub)
        vals = [100 * sum(p[k] for p in sub) / n for k, _ in feats]
        first = [100 * sum(p[k] for p in sub if p["origin"] == "first version") / n for k, _ in feats]
        a.barh(range(len(feats)), first, color=COL["first version"])
        a.barh(range(len(feats)), [v - f for v, f in zip(vals, first)], left=first, color=COL["added"])
        for i, v in enumerate(vals):
            a.text(v + 1, i, f"{v:.0f}%", va="center", fontsize=9)
        a.set_yticks(range(len(feats)))
        a.set_yticklabels([l for _, l in feats])
        a.invert_yaxis()
        a.set_xlim(0, 115)
        a.set_xlabel(f"Share of the {n} papers (%)")
        a.set_title("(c) Referencing")
        # (d) access
        a = ax[1, 1]
        cats = ["Open", "Partially open", "Closed", "Publisher licence", "Unknown"]
        left = [0] * len(cats)
        for o in ORIGINS:
            c = Counter(p["access"] for p in sub if p["origin"] == o)
            vals = [c[k] for k in cats]
            a.barh(range(len(cats)), vals, left=left, color=COL[o])
            left = [x + v for x, v in zip(left, vals)]
        a.set_yticks(range(len(cats)))
        a.set_yticklabels(cats)
        a.invert_yaxis()
        a.set_xlabel("Papers")
        a.set_title("(d) Accessibility (rights metadata)")
        for a in ax.flat:
            a.spines[["top", "right"]].set_visible(False)
        handles, labels = ax[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.02))
        fig.suptitle(f"{title} of the revised release (n = {n})", y=1.07, fontsize=12)
        fig.tight_layout()
        for ext in ("pdf", "png"):
            fig.savefig(FIG / f"fig_overview_{t}.{ext}", dpi=200, bbox_inches="tight")
        plt.close(fig)
        print(f"wrote figures/fig_overview_{t}")


if __name__ == "__main__":
    main()
