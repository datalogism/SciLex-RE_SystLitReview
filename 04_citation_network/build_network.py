"""Build the interactive citation network of the revised review (sigma.js / OII template).

Same construction as the first version: the papers of the review and their one-hop
neighbourhood in both directions (the works they cite and the works citing them), from the
citation caches of the SciLEx review (OpenCitations / Semantic Scholar / Crossref).

    python build_network.py --review C:/Users/<you>/SciLEx/Survey2026 [--v1-bib ../03_annotation/data/corpus_v1.bib]

Writes data.json (nodes, edges, layout, metrics), config.json (titles, legend, colours) and
network_stats.json (figures quoted in Section 4.1) next to index.html.
Needs: networkx, scipy (layout and Louvain communities).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
SEED = 13
TYPES = [  # (Zotero collection, attribute value, colour); first match gives the colour
    ("Review or State of the art", "survey", (0, 183, 218)),
    ("Benchmark", "benchmark", (152, 78, 163)),
    ("Dataset", "dataset", (255, 116, 62)),
    ("Model or Method", "model", (104, 173, 54)),
]
GREY = (220, 220, 220)
EDGE_GREY = (190, 190, 190)


def rgb(c) -> str:
    return f"rgb({c[0]},{c[1]},{c[2]})"


def norm_doi(d: str) -> str:
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return "" if d in ("", "na", "nan") else d


def year_of(date: str) -> str:
    m = re.search(r"(19|20)\d\d", date or "")
    return m.group(0) if m else ""


def v1_dois(path: Path | None) -> set[str]:
    if not path or not path.exists():
        return set()
    text = path.read_text(encoding="utf-8")
    return {norm_doi(d) for d in re.findall(r"\n\s*doi\s*=\s*\{([^}]*)\}", text, flags=re.I)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", type=Path, default=None,
                    help="SciLEx review folder; default: the frozen inputs in ./data (00_freeze_inputs.py)")
    ap.add_argument("--v1-bib", type=Path, default=HERE.parent / "03_annotation" / "data" / "corpus_v1.bib")
    a = ap.parse_args()
    csv.field_size_limit(10 ** 9)
    if a.review:
        out = a.review / "output" / a.review.name
        rows = list(csv.DictReader((out / "aggregated_results.csv").open(encoding="utf-8"), delimiter=";"))
    else:
        out = HERE / "data"
        rows = list(csv.DictReader((out / "review_papers.csv").open(encoding="utf-8")))
    refs = json.loads((out / "citations_cache.json").read_text(encoding="utf-8"))   # paper -> works it cites
    citers = json.loads((out / "citers_cache.json").read_text(encoding="utf-8"))    # paper -> works citing it
    refs = {norm_doi(k): [norm_doi(x) for x in v if norm_doi(x)] for k, v in refs.items()}
    citers = {norm_doi(k): [norm_doi(x) for x in v if norm_doi(x)] for k, v in citers.items()}
    first = v1_dois(a.v1_bib)

    # items discarded by a person (DELETED_BY:<ORCID>, e.g. duplicate Zotero items) are not papers of the review
    rows = [r for r in rows if not any(t.strip().startswith("DELETED_BY:") and not t.strip().startswith("DELETED_BY:filter:")
                                       for t in (r.get("tags") or "").split(";"))]
    g = nx.DiGraph()
    core = {}
    types_of = defaultdict(list)  # a paper filed under several types (several Zotero items, same DOI) keeps them all
    for r in rows:
        doi = norm_doi(r["DOI"])
        nid = doi or f"zotero:{r['zotero_key']}"
        colls = [c.strip() for c in (r["zotero_collections"] or "").split(";")]
        types = [t for coll, t, _ in TYPES if any(c == coll or c.endswith(f"/ {coll}") for c in colls)]
        if not types:  # not filed in a typed collection yet: its PAPER_TYPE tags
            tags = {x.strip() for x in (r.get("tags") or "").split(";")}
            types = [t for coll, t, _ in TYPES if f"PAPER_TYPE:{coll}" in tags]
        types_of[nid] += [t for t in types if t not in types_of[nid]]
        types = types_of[nid]
        colour = next((c for coll, t, c in TYPES if t in types), GREY)
        core[nid] = True
        g.add_node(nid, core=True, title=r["title"], label=((r.get("shortTitle") or "").strip() if (r.get("shortTitle") or "").strip() not in ("", "NA", "nan") else r["title"])[:150],
                   year=year_of(r["date"]), url=f"https://doi.org/{doi}" if doi else (r.get("url") or ""),
                   types=types, colour=colour,
                   origin="first version" if doi and doi in first else "added by the revision")
    for doi in list(core):
        for x in refs.get(doi, []):
            if x != doi:
                g.add_edge(doi, x)
        for x in citers.get(doi, []):
            if x != doi:
                g.add_edge(x, doi)
    for n, d in g.nodes(data=True):
        if not d.get("core"):
            d.update(core=False, title="", label=n, year="", url=f"https://doi.org/{n}", types=[],
                     colour=GREY, origin="cited or citing work")

    # ---- metrics
    und = g.to_undirected()
    pr = nx.pagerank(g)
    comms = nx.community.louvain_communities(und, seed=SEED)
    comm_of = {n: i for i, c in enumerate(sorted(comms, key=len, reverse=True)) for n in c}
    modularity = nx.community.modularity(und, comms)
    giant = und.subgraph(max(nx.connected_components(und), key=len))
    stats = {
        "papers_in_review": len(rows),
        "papers_with_citation_data": sum(1 for n in core if n in refs or n in citers),
        "nodes": g.number_of_nodes(), "edges": g.number_of_edges(),
        "core_nodes": len(core), "neighbour_nodes": g.number_of_nodes() - len(core),
        "density": nx.density(und), "average_degree": 2 * und.number_of_edges() / und.number_of_nodes(),
        "modularity": modularity, "communities": len(comms),
        "communities_with_10_plus_nodes": sum(1 for c in comms if len(c) >= 10),
        "giant_component_nodes": giant.number_of_nodes(),
        "diameter_giant_component_approx": nx.approximation.diameter(giant, seed=SEED),
        "average_clustering": nx.average_clustering(und),
        "core_by_type": dict(Counter(t for n in core for t in g.nodes[n]["types"])),
        "core_by_origin": dict(Counter(g.nodes[n]["origin"] for n in core)),
    }

    # ---- layout: force-directed on the backbone (review papers + works linked to 2+ papers),
    # leaves (works linked to a single paper) placed around their paper
    backbone = [n for n in und if g.nodes[n]["core"] or und.degree(n) >= 2]
    bset = set(backbone)
    # 1. communities placed according to the citations between them
    q = nx.Graph()
    for i in set(comm_of.values()):
        q.add_node(i, size=sum(1 for n in bset if comm_of[n] == i))
    for s, t in und.edges():
        cs, ct = comm_of[s], comm_of[t]
        if cs != ct:
            w = q.get_edge_data(cs, ct, {"weight": 0})["weight"]
            q.add_edge(cs, ct, weight=w + 1)
    qpos = nx.spring_layout(q, seed=SEED, weight="weight", k=2.5 / math.sqrt(max(q.number_of_nodes(), 1)), iterations=200)
    total = max(len(bset), 1)
    pos = {}
    # 2. each community laid out on its own, with a radius growing with its size
    for i, (cx, cy) in qpos.items():
        members = [n for n in backbone if comm_of[n] == i]  # in graph order: a set would vary between runs
        if not members:
            continue
        radius = 0.9 * math.sqrt(len(members) / total)
        sub = und.subgraph(members)
        local = (nx.spring_layout(sub, seed=SEED, iterations=60, k=1.5 / math.sqrt(len(members)))
                 if len(members) > 1 else {members[0]: (0.0, 0.0)})
        for n, (x, y) in local.items():
            pos[n] = (3 * cx + radius * x, 3 * cy + radius * y)
    # 3. review papers without any citation data: on a ring around the network
    rng = random.Random(SEED)
    lonely = [n for n in pos if und.degree(n) == 0]
    if lonely:
        xs = [p[0] for n, p in pos.items() if und.degree(n) > 0]
        ys = [p[1] for n, p in pos.items() if und.degree(n) > 0]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        dists = sorted(math.hypot(x - cx, y - cy) for x, y in zip(xs, ys))
        r90 = dists[int(0.9 * (len(dists) - 1))]
        # pull the few far-away small communities in, so that they do not set the scale
        for n, (x, y) in list(pos.items()):
            d = math.hypot(x - cx, y - cy)
            if d > 1.1 * r90:
                f = (1.1 * r90 + 0.1 * r90 * rng.random()) / d
                pos[n] = (cx + (x - cx) * f, cy + (y - cy) * f)
        r = 1.35 * r90
        for j, n in enumerate(sorted(lonely)):
            ang = 2 * math.pi * j / len(lonely)
            pos[n] = (cx + r * math.cos(ang), cy + r * math.sin(ang))
    leaves = defaultdict(list)
    for n in und:
        if n not in pos:
            leaves[next(iter(und[n]))].append(n)
    for parent, kids in leaves.items():
        px, py = pos[parent]
        for i, k in enumerate(kids):
            ang = 2 * math.pi * i / len(kids) + rng.random() * 0.3
            rad = 0.02 + 0.006 * math.sqrt(len(kids)) * rng.random()
            pos[k] = (px + rad * math.cos(ang), py + rad * math.sin(ang))

    # ---- sigma.js data (OII template format)
    indeg = dict(g.in_degree())
    nodes, ids = [], {}
    for i, (n, d) in enumerate(g.nodes(data=True)):
        ids[n] = str(i)
        size = (3 + 2 * math.log1p(indeg[n])) if d["core"] else (1 + math.log1p(indeg[n]))
        nodes.append({
            "id": str(i), "label": d["label"], "x": round(pos[n][0] * 1000, 2), "y": round(pos[n][1] * 1000, 2),
            "size": round(size, 2), "color": rgb(d["colour"]),
            "attributes": {
                "title": d["title"] or n, "typeofpaper": "/".join(d["types"]) or "cited or citing work",
                "origin": d["origin"], "year": d["year"], "url": d["url"],
                "Modularity Class": str(comm_of.get(n, -1)), "PageRank": f"{pr[n]:.6g}",
                "In-Degree": str(indeg[n]), "Out-Degree": str(g.out_degree(n)),
            },
        })
    edges = []
    for j, (s, t) in enumerate(g.edges()):
        both = g.nodes[s]["core"] and g.nodes[t]["core"]
        c = g.nodes[s]["colour"] if both else EDGE_GREY
        edges.append({"id": str(j), "source": ids[s], "target": ids[t], "size": 1.0, "color": rgb(c), "attributes": {}})
    # full network, and a lighter backbone (review papers + works linked to 2+ review papers)
    keep = {ids[n] for n in backbone}
    back_nodes = [nd for nd in nodes if nd["id"] in keep]
    back_edges = [e for e in edges if e["source"] in keep and e["target"] in keep]
    (HERE / "data_full.json").write_text(json.dumps({"nodes": nodes, "edges": edges}), encoding="utf-8")
    (HERE / "data.json").write_text(json.dumps({"nodes": back_nodes, "edges": back_edges}), encoding="utf-8")
    stats["backbone_nodes"], stats["backbone_edges"] = len(back_nodes), len(back_edges)
    (HERE / "network_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")

    template = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    legend = "green: models, orange: datasets, purple: benchmarks, blue: surveys; grey: cited or citing works"
    for name, data, title, intro in [
        ("config.json", "data.json", "Citation Network SciLEx RE (revised release)",
         f"Backbone view: the {len(core)} papers of the review and the works linked to at least two of them "
         f"({len(back_nodes):,} nodes, {len(back_edges):,} citations). {legend}. "
         f"Full network: index.html?config=config_full.json"),
        ("config_full.json", "data_full.json", "Citation Network SciLEx RE (revised release, full)",
         f"Full one-hop network: the {len(core)} papers of the review, the works they cite and the works citing them "
         f"({stats['nodes']:,} nodes, {stats['edges']:,} citations). {legend}."),
    ]:
        cfg = json.loads(json.dumps(template))
        cfg["data"] = data
        cfg["text"]["title"], cfg["text"]["intro"] = title, intro
        cfg["features"]["groupSelectorAttribute"] = "typeofpaper"
        (HERE / name).write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
