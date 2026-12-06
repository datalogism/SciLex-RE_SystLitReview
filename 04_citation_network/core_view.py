"""Review-papers-only view of the citation network, with its own spatialisation.

    python core_view.py

Keeps the 370 papers of the review and the citations between them (cited or citing works outside
the review are dropped), recomputes a ForceAtlas2 layout on this subgraph (LinLog mode, which
separates communities), places review papers linked to no other review paper in a compact grid
below, sizes nodes by citations received from the review corpus, and writes data_core.json and
config_core.json. Open with index.html?config=config_core.json.
"""

from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
SEED = 13
GREY_ORIGIN = "cited or citing work"
BIB = HERE.parent / "00_corpus" / "corpus.bib"           # release export (notice fields, tags)
META = HERE.parent / "03_annotation" / "data" / "release_metadata.csv"
PAPERS = HERE.parent / "00_corpus" / "papers.csv"         # same Zotero keys as corpus.bib (eprint field)
# Zotero keys of the release group (the .bib export comes from another library)
GROUP_KEYS = HERE.parent / "04_survey_coverage" / "data" / "corpus.csv"
ZOTERO_GROUP = "6768790"  # release group (6070963 = first version)
TYPE_NAMES = {"model": "Model or Method", "dataset": "Dataset",
              "survey": "Review or State of the art", "benchmark": "Benchmark"}
WORKFLOW = ("ANNOT:", "ANNOT_VALID_BY:", "DELETED_BY:")
GRID = HERE.parent / "03_annotation" / "data" / "grid_v7.csv"


def grid() -> list[dict]:
    """Dimensions of the V7 annotation grid (tag, group, description)."""
    rows = list(csv.DictReader(GRID.open(encoding="utf-8")))
    return [{"tag": r["tag"], "group": r["Group"], "detail": r["detail"]} for r in rows]


def norm_doi(d: str) -> str:
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return "" if d in ("", "na", "nan") else d


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def unlatex(s: str) -> str:
    s = s.replace(r"\textasciicircum{}", "^").replace(r"\textasciicircum", "^")
    s = s.replace(r"\_", "_").replace(r"\&", "&").replace(r"\%", "%")
    s = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", s)
    return re.sub(r"\s+", " ", s.replace("{", "").replace("}", "")).strip()


def read_bib(path: Path) -> list[dict]:
    """Entries of a BibTeX file (brace-balanced field values)."""
    text, out, i = path.read_text(encoding="utf-8"), [], 0
    while (i := text.find("@", i)) >= 0:
        j = text.find("{", i)
        k = text.find(",", j)
        if j < 0 or k < 0:
            break
        e, pos = {"_type": text[i + 1:j].strip().lower()}, k + 1
        while True:
            m = re.compile(r"\s*(\w+)\s*=\s*").match(text, pos)
            if not m:
                break
            pos = m.end()
            if text[pos] == "{":
                depth, start = 0, pos
                while True:
                    depth += {"{": 1, "}": -1}.get(text[pos], 0)
                    pos += 1
                    if depth == 0:
                        break
                val = text[start + 1:pos - 1]
            else:
                m2 = re.compile(r"[^,}]*").match(text, pos)
                val, pos = m2.group(0), m2.end()
            e[m.group(1).lower()] = val
            m3 = re.compile(r"\s*,").match(text, pos)
            if not m3:
                break
            pos = m3.end()
        out.append(e)
        i = pos
    return out


def text(v) -> str:
    v = (v or "").strip()
    return "" if v.upper() in ("NA", "NAN", "NONE") else v


def access_of(meta: dict, bib: dict, tags: list[str]) -> str:
    """Same rule as SciLEx (gui/services/coverage.access_of)."""
    if text(meta.get("pdf_url")) or "HavePDF" in tags:
        return "open (PDF)"
    rights = " ".join(text(x) for x in (meta.get("rights"), bib.get("copyright")))
    if re.search(r"restricted|closed|subscription", rights, re.I):
        return "restricted"
    where = " ".join(text(x) for x in (bib.get("url"), bib.get("doi"), meta.get("DOI")))
    if re.search(r"open|creativecommons|\bcc[- ]?(by|0)\b|public domain", rights, re.I) or \
            re.search(r"arxiv\.org|10\.48550/arxiv", where, re.I):
        return "open"
    return "unknown"


GRID_TAGS: list[str] = []
# grid dimensions left out of the notices and filters (screening workflow, free notes)
SKIP_DIMS = {"SCREEN", "EXCLUSION", "INCLUSION_EXCEPTION", "KEY_FINDINGS"}


def useful(tags: list[str]) -> list[str]:
    """Annotation tags worth showing: V7 grid dimensions only (no workflow, screening,
    legacy or -AUTO tags), without the values still to fill (``?``)."""
    out = []
    for t in tags:
        dim, sep, value = t.partition(":")
        if sep and dim in GRID_TAGS and dim not in SKIP_DIMS and value.strip() not in ("", "?"):
            out.append(t)
    return out


def notices(nodes: list[dict]) -> dict[str, dict]:
    """Explore-like notice of each review paper (read-only), keyed by node id."""
    bib = read_bib(BIB)
    csv.field_size_limit(10 ** 9)
    meta = {r["zotero_key"]: r for r in csv.DictReader(PAPERS.open(encoding="utf-8"))}
    meta.update({r["zotero_key"]: r for r in csv.DictReader(META.open(encoding="utf-8"))})
    by_doi = {norm_doi(e.get("doi")): e for e in bib if norm_doi(e.get("doi"))}
    by_title = {norm_title(unlatex(e.get("title", ""))): e for e in bib}
    group_key = {}
    for r in csv.DictReader(GROUP_KEYS.open(encoding="utf-8")):
        if norm_doi(r["doi"]):
            group_key.setdefault(norm_doi(r["doi"]), r["zotero_key"])
        group_key.setdefault(norm_title(r["title"]), r["zotero_key"])
    out, missing = {}, 0
    for n in nodes:
        a = n["attributes"]
        doi = norm_doi(a.get("url", "")) if "doi.org" in a.get("url", "") else ""
        e = by_doi.get(doi) or by_title.get(norm_title(a.get("title")))
        if e is None:
            missing += 1
            e = {}
        m = meta.get(text(e.get("eprint")), {})
        d0 = doi or norm_doi(e.get("doi")) or norm_doi(m.get("DOI"))
        key = group_key.get(d0) or group_key.get(norm_title(unlatex(e.get("title", "")) or a.get("title"))) or ""
        tags = [unlatex(t) for t in re.split(r",\s*(?=[A-Za-z])", e.get("keywords", "")) if t.strip()]
        for dim in GRID_TAGS:  # grid dimensions exported as their own bib fields (task, ptm)
            if dim.lower() in e and not any(t.startswith(dim + ":") for t in tags):
                tags += [f"{dim}:{v.strip()}" for v in unlatex(e[dim.lower()]).split(",") if v.strip()]
        github = text(m.get("github_repo")) or text(m.get("code_repository"))
        links = []
        if key:
            links += [("Open in Zotero", f"zotero://select/groups/{ZOTERO_GROUP}/items/{key}"),
                      ("zotero.org", f"https://www.zotero.org/groups/{ZOTERO_GROUP}/items/{key}")]
        d = doi or norm_doi(e.get("doi")) or norm_doi(m.get("DOI"))
        if d:
            links.append((d, f"https://doi.org/{d}"))
        if text(e.get("url")).startswith("http"):
            links.append(("Web page", text(e.get("url"))))
        for label, col in (("Papers with Code", "pwc_url"), ("Code", "github_repo"),
                           ("Linked Papers With Code", "lpwc_paper")):
            v = text(m.get(col)).split(";")[0]
            if v.startswith("http"):
                links.append((label, v))
        venue = text(m.get("conferenceName")) or text(m.get("journalAbbreviation")) or \
            unlatex(text(e.get("booktitle")) or text(e.get("journal")))
        counts = []
        if text(m.get("crossref_cited_by")):
            counts.append(("Crossref citations", int(float(m["crossref_cited_by"]))))
        counts += [("Citing papers (network)", int(a.get("In-Degree", 0))),
                   ("Cited in corpus", int(a.get("Cited by review papers", 0))),
                   ("References (network)", int(a.get("Out-Degree", 0)))]
        collections = [c.strip() for c in text(m.get("zotero_collections")).split(";") if c.strip()]
        out[n["id"]] = {
            "key": key, "title": unlatex(e.get("title", "")) or a.get("title", ""),
            "authors": unlatex(e.get("author", "")).replace(" and ", ", "),
            "year": text(e.get("year")) or a.get("year", ""), "venue": venue,
            "itemType": text(m.get("itemType")) or e.get("_type", ""),
            "types": [TYPE_NAMES.get(t, t) for t in a["typeofpaper"].split("/")],
            "access": access_of(m, e, tags),
            "code": bool(github) or "HaveGithub" in tags or bool(re.search(r"github\.com|gitlab\.", text(e.get("url")))),
            "doi": d, "links": links, "collections": collections,
            "assigned": [t.split(":", 1)[1] for t in tags if t.startswith("ANNOT:")],
            "validated": [t.split(":", 1)[1] for t in tags if t.startswith("ANNOT_VALID_BY:")],
            "counts": counts, "abstract": unlatex(e.get("abstract", "")),
            "tags": useful(tags),
        }
    print(f"notices: {len(out) - missing} matched to the release export, {missing} without metadata")
    return out


def main() -> None:
    data = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
    nodes = [n for n in data["nodes"] if n["attributes"]["origin"] != GREY_ORIGIN]
    keep = {n["id"] for n in nodes}
    byid = {n["id"]: n for n in nodes}
    edges = [e for e in data["edges"] if e["source"] in keep and e["target"] in keep]

    g = nx.Graph()
    g.add_nodes_from(n["id"] for n in nodes)  # in file order: a set would make the layout vary between runs
    g.add_edges_from((e["source"], e["target"]) for e in edges)
    indeg = {n: 0 for n in keep}
    for e in edges:
        indeg[e["target"]] += 1

    linked = [n for n in g if g.degree(n) > 0]
    lonely = sorted((n for n in g if g.degree(n) == 0), key=lambda n: byid[n]["label"].lower())
    sizes = {n: 2 + 2.2 * math.sqrt(indeg[n]) for n in keep}

    sub = g.subgraph(linked)
    pos = nx.forceatlas2_layout(sub, max_iter=2000, scaling_ratio=4.0, gravity=1.0, linlog=True,
                                distributed_action=True, node_size={n: sizes[n] for n in linked},
                                seed=SEED)
    pos = {n: (float(x), float(y)) for n, (x, y) in pos.items()}
    if any(math.isnan(v) for p in pos.values() for v in p):
        raise SystemExit("ForceAtlas2 returned NaN positions")
    # normalise to a fixed box
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    span = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    pos = {n: ((x - min(xs)) / span * 1000, (y - min(ys)) / span * 1000) for n, (x, y) in pos.items()}
    ymax = max(p[1] for p in pos.values())
    if lonely:  # compact grid below the network
        cols = math.ceil(math.sqrt(len(lonely) * 4))
        step = 1000 / max(cols - 1, 1)
        for i, n in enumerate(lonely):
            pos[n] = ((i % cols) * step, ymax + 90 + (i // cols) * step * 0.8)

    dims = grid()
    GRID_TAGS[:] = [d["tag"] for d in dims]
    notice = notices(nodes)
    out_nodes = []
    for n in nodes:
        m = json.loads(json.dumps(n))
        m["x"], m["y"] = round(pos[n["id"]][0], 2), round(pos[n["id"]][1], 2)
        m["size"] = round(sizes[n["id"]], 2)
        m["attributes"]["Cited by review papers"] = str(indeg[n["id"]])
        m["notice"] = notice[n["id"]]
        m["notice"]["counts"] = [(k, indeg[n["id"]] if k == "Cited in corpus" else v)
                                 for k, v in m["notice"]["counts"]]
        m["linked"] = g.degree(n["id"]) > 0
        out_nodes.append(m)
    colour = {n["id"]: n["color"] for n in nodes}
    out_edges = []
    for j, e in enumerate(edges):
        c = colour[e["source"]].replace("rgb(", "rgba(").replace(")", ",0.35)")
        out_edges.append({"id": str(j), "source": e["source"], "target": e["target"], "size": 1.0,
                          "color": c, "attributes": {}})
    (HERE / "data_core.json").write_text(json.dumps({"nodes": out_nodes, "edges": out_edges, "grid": dims}, ensure_ascii=False), encoding="utf-8")

    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    cfg["data"] = "data_core.json"
    cfg["text"]["title"] = "Citation Network SciLEx RE (review papers only)"
    cfg["text"]["intro"] = (
        f"The {len(nodes)} papers of the review and the {len(out_edges):,} citations between them; "
        f"ForceAtlas2 layout (LinLog). Node size: citations received from review papers. "
        f"Papers linked to no other review paper ({len(lonely)}) are in the grid below. "
        "green: models, orange: datasets, purple: benchmarks, blue: surveys. "
        "Other views: index.html?config=config.json (backbone), index.html?config=config_full.json (full network).")
    cfg["groups"] = [gp for gp in cfg["groups"] if gp["key"] != GREY_ORIGIN]
    cfg["sigma"]["drawingProperties"]["labelThreshold"] = 5
    cfg["sigma"]["graphProperties"].update(minNodeSize=1.5, maxNodeSize=14, minEdgeSize=0.4, maxEdgeSize=0.8)
    (HERE / "config_core.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(nodes)} review papers, {len(out_edges)} citations, {len(lonely)} in the grid")


if __name__ == "__main__":
    main()
