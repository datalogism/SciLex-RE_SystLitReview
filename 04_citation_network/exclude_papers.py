"""Remove papers from the built network without re-collecting citations.

    python exclude_papers.py
    python relayout.py && python core_view.py && python global_structure.py

Run after build_network.py. Removes the papers listed in EXCLUDE, their citations, and the
cited or citing works that were in the network only through them; recomputes degrees, PageRank,
Louvain communities (seed 13) and network_stats.json, rewrites data_full.json and the backbone
(data_original.json: review papers + works linked to 2+ review papers) and the intro of the two
sigma configs. The files as built are kept once as *_as_built.json.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
SEED = 13
GREY = "cited or citing work"
EXCLUDE = {
    # this review itself (arXiv preprint of the first version): not part of the release
    "10.48550/arxiv.2511.03610": "the review itself (preprint of the first version)",
    # a GitHub-repository item (no DOI), not a paper: the paper 12 Shades of RDF is in the network through its DOI
    "https://github.com/datalogism/12shadesofrdfsyntax": "12ShadesOfRDF GitHub repository (software item, Zotero MAUIPPK9)",
}


def doi_of(node: dict) -> str:
    url = node["attributes"].get("url", "").lower()
    return url.split("doi.org/", 1)[1] if "doi.org/" in url else ""


def keep_copy(name: str) -> Path:
    src, dst = HERE / name, HERE / name.replace(".json", "_as_built.json")
    if not dst.exists():
        shutil.copyfile(src, dst)
    return dst


def main() -> None:
    full = json.loads(keep_copy("data_full.json").read_text(encoding="utf-8"))
    back = json.loads(keep_copy("data_original.json").read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in full["nodes"]}
    drop = {i for i, n in nodes.items() if doi_of(n) in EXCLUDE or n["attributes"].get("url", "").lower() in EXCLUDE}
    edges = [e for e in full["edges"] if e["source"] not in drop and e["target"] not in drop]
    linked = {e["source"] for e in edges} | {e["target"] for e in edges}
    is_core = {i: n["attributes"]["origin"] != GREY for i, n in nodes.items()}
    orphans = {i for i in nodes if i not in drop and not is_core[i] and i not in linked}
    keep = [i for i in nodes if i not in drop and i not in orphans]
    print(f"excluded {len(drop)} paper(s); {len(orphans)} works were linked only to them")

    g = nx.DiGraph()
    g.add_nodes_from(keep)
    g.add_edges_from((e["source"], e["target"]) for e in edges)
    und = g.to_undirected()
    pr = nx.pagerank(g)
    comms = nx.community.louvain_communities(und, seed=SEED)
    comm_of = {n: i for i, c in enumerate(sorted(comms, key=len, reverse=True)) for n in c}
    core = [i for i in keep if is_core[i]]
    cset = set(core)
    for i in keep:
        a = nodes[i]["attributes"]
        a.update({"Modularity Class": str(comm_of[i]), "PageRank": f"{pr[i]:.6g}",
                  "In-Degree": str(g.in_degree(i)), "Out-Degree": str(g.out_degree(i))})
    full_out = {"nodes": [nodes[i] for i in keep], "edges": edges}
    (HERE / "data_full.json").write_text(json.dumps(full_out), encoding="utf-8")

    # backbone: review papers + works linked to at least two review papers
    core_links = Counter()
    for s, t in und.edges():
        if s in cset and t not in cset:
            core_links[t] += 1
        elif t in cset and s not in cset:
            core_links[s] += 1
    bset = {i for i in keep if i in cset or core_links[i] >= 2}
    bnodes = []
    for n in back["nodes"]:
        if n["id"] in bset:
            n["attributes"].update({k: nodes[n["id"]]["attributes"][k]
                                    for k in ("Modularity Class", "PageRank", "In-Degree", "Out-Degree")})
            bnodes.append(n)
    bedges = [e for e in back["edges"] if e["source"] in bset and e["target"] in bset]
    (HERE / "data_original.json").write_text(json.dumps({"nodes": bnodes, "edges": bedges}), encoding="utf-8")

    stats = json.loads(keep_copy("network_stats.json").read_text(encoding="utf-8"))
    giant = und.subgraph(max(nx.connected_components(und), key=len))
    stats.update({
        "excluded": EXCLUDE,
        "nodes": g.number_of_nodes(), "edges": g.number_of_edges(),
        "core_nodes": len(core), "neighbour_nodes": len(keep) - len(core),
        "density": nx.density(und), "average_degree": 2 * und.number_of_edges() / und.number_of_nodes(),
        "modularity": nx.community.modularity(und, comms), "communities": len(comms),
        "communities_with_10_plus_nodes": sum(1 for c in comms if len(c) >= 10),
        "giant_component_nodes": giant.number_of_nodes(),
        "diameter_giant_component_approx": nx.approximation.diameter(giant, seed=SEED),
        "average_clustering": nx.average_clustering(und),
        "core_by_type": dict(Counter(t for i in core for t in nodes[i]["attributes"]["typeofpaper"].split("/"))),
        "core_by_origin": dict(Counter(nodes[i]["attributes"]["origin"] for i in core)),
        "backbone_nodes": len(bnodes), "backbone_edges": len(bedges),
    })
    (HERE / "network_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")

    legend = "green: models, orange: datasets, purple: benchmarks, blue: surveys; grey: cited or citing works"
    for name, intro in [
        ("config.json", f"Backbone view: the {len(core)} papers of the review and the works linked to at least two "
                        f"of them ({len(bnodes):,} nodes, {len(bedges):,} citations). {legend}. "
                        f"Full network: explore.html?config=config_full.json"),
        ("config_full.json", f"Full one-hop network: the {len(core)} papers of the review, the works they cite and "
                             f"the works citing them ({g.number_of_nodes():,} nodes, {g.number_of_edges():,} "
                             f"citations). {legend}."),
    ]:
        cfg = json.loads((HERE / name).read_text(encoding="utf-8"))
        cfg["text"]["intro"] = intro
        (HERE / name).write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in stats.items() if k != "excluded"}, indent=1))


if __name__ == "__main__":
    main()
