"""Global-structure metrics of the citation network (Section 4.1.1), from data_full.json.

    python global_structure.py

Writes global_structure.json. Complements network_stats.json (written by build_network.py) with:
- the construction effect (how many neighbour works touch only one review paper);
- citations among review papers only (the "core" subgraph);
- clustering compared with a random graph of the same size and density;
- stability of the Louvain partition over several seeds;
- the check asked by reviewer CLM1: for each community of 10+ nodes, the type of its most
  cited review paper (by citations received inside the whole network), and the type mix of
  the review papers it contains.
"""

from __future__ import annotations

import json
import random
import statistics
from collections import Counter
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
SEEDS = [13, 1, 2, 3, 4]
PRIORITY = ["dataset", "benchmark", "model", "survey"]  # survey last: papers also filed as surveys are mostly mistyped


def main() -> None:
    data = json.loads((HERE / "data_full.json").read_text(encoding="utf-8"))
    g = nx.DiGraph()
    for n in data["nodes"]:
        a = n["attributes"]
        core = a["origin"] != "cited or citing work"
        # one type per paper: a paper filed under several types (e.g. DocRED, a dataset and its baseline model) is
        # counted once, as dataset, then benchmark, then model, then survey, so that shares sum to 100%
        types = [t for t in a["typeofpaper"].split("/") if t] if core else []
        types = sorted(types, key=lambda t: PRIORITY.index(t) if t in PRIORITY else len(PRIORITY))[:1]
        g.add_node(n["id"], label=n["label"], core=core, types=types,
                   comm=int(a["Modularity Class"]), year=a["year"])
    for e in data["edges"]:
        g.add_edge(e["source"], e["target"])
    und = g.to_undirected()
    core = [n for n in g if g.nodes[n]["core"]]
    cset = set(core)
    N, E = und.number_of_nodes(), und.number_of_edges()
    out: dict = {"nodes": N, "edges_directed": g.number_of_edges(), "edges_undirected": E}

    # -- construction effect
    neigh = [n for n in g if not g.nodes[n]["core"]]
    touch = Counter(sum(1 for m in und[n] if m in cset) for n in neigh)
    out["neighbours"] = len(neigh)
    out["neighbours_linked_to_one_review_paper"] = touch[1]
    out["neighbours_linked_to_2plus_review_papers"] = sum(v for k, v in touch.items() if k >= 2)
    out["neighbours_linked_to_5plus_review_papers"] = sum(v for k, v in touch.items() if k >= 5)
    out["neighbour_neighbour_edges"] = sum(1 for s, t in und.edges() if s not in cset and t not in cset)
    out["reciprocal_pairs"] = sum(1 for s, t in g.edges() if g.has_edge(t, s)) // 2
    out["is_dag"] = nx.is_directed_acyclic_graph(g)
    degs = [d for _, d in und.degree()]
    out["degree_median"] = statistics.median(degs)
    out["degree_max"] = max(degs)
    out["core_degree_median"] = statistics.median(und.degree(n) for n in core)
    out["core_in_degree_median"] = statistics.median(g.in_degree(n) for n in core)
    out["core_out_degree_median"] = statistics.median(g.out_degree(n) for n in core)

    # -- review papers among themselves
    sub = g.subgraph(core)
    usub = sub.to_undirected()
    out["core_internal_edges"] = sub.number_of_edges()
    out["core_isolated_internally"] = sum(1 for n in core if usub.degree(n) == 0)
    out["core_no_citation_data"] = sum(1 for n in core if und.degree(n) == 0)
    comps = sorted(nx.connected_components(usub), key=len, reverse=True)
    out["core_internal_largest_component"] = len(comps[0])
    out["core_internal_density"] = nx.density(usub)

    # -- clustering vs random graph of same size/density
    p = 2 * E / (N * (N - 1))
    out["average_clustering"] = nx.average_clustering(und)
    out["transitivity"] = nx.transitivity(und)
    out["random_graph_expected_clustering"] = p
    out["clustering_ratio_to_random"] = out["average_clustering"] / p
    out["core_average_clustering"] = statistics.mean(nx.clustering(und, core).values())

    # -- path lengths on the giant component (sampled BFS)
    giant = und.subgraph(max(nx.connected_components(und), key=len))
    rng = random.Random(13)
    lengths = []
    for s in rng.sample(list(giant), 300):
        lengths.extend(d for d in nx.single_source_shortest_path_length(giant, s).values() if d > 0)
    out["giant_component_mean_shortest_path_sampled"] = statistics.mean(lengths)
    out["giant_component_share_pairs_within_4_hops"] = sum(1 for d in lengths if d <= 4) / len(lengths)

    # -- Louvain stability
    mods, ncs = [], []
    for s in SEEDS:
        cs = nx.community.louvain_communities(und, seed=s)
        mods.append(nx.community.modularity(und, cs))
        ncs.append(sum(1 for c in cs if len(c) >= 10))
    out["louvain_modularity_over_seeds"] = [round(m, 4) for m in mods]
    out["louvain_communities_10plus_over_seeds"] = ncs

    # -- CLM1: what anchors each community (partition stored in data_full.json, seed 13)
    comms: dict[int, list] = {}
    for n in g:
        comms.setdefault(g.nodes[n]["comm"], []).append(n)
    rows = []
    for c, members in sorted(comms.items(), key=lambda kv: -len(kv[1])):
        if len(members) < 10:
            continue
        cm = [n for n in members if n in cset]
        if not cm:
            continue
        top = max(cm, key=lambda n: g.in_degree(n))
        mix = Counter(t for n in cm for t in g.nodes[n]["types"])
        rows.append({"community": c, "size": len(members), "review_papers": len(cm),
                     "top_paper": g.nodes[top]["label"], "top_paper_types": g.nodes[top]["types"],
                     "top_paper_in_degree": g.in_degree(top), "review_paper_types": dict(mix)})
    out["communities_10plus_with_review_papers"] = len(rows)
    first = Counter(r["top_paper_types"][0] if len(r["top_paper_types"]) == 1 else "/".join(sorted(r["top_paper_types"]))
                    for r in rows)
    out["anchor_type_counts"] = dict(first)
    out["anchor_is_dataset_or_benchmark"] = sum(1 for r in rows if {"dataset", "benchmark"} & set(r["top_paper_types"]))
    out["communities_containing_a_dataset_or_benchmark_paper"] = sum(
        1 for r in rows if r["review_paper_types"].get("dataset", 0) + r["review_paper_types"].get("benchmark", 0) > 0)
    out["community_table"] = rows
    big = [r for r in rows if r["review_papers"] >= 5]
    out["communities_5plus_review_papers"] = {
        "count": len(big), "review_papers": sum(r["review_papers"] for r in big),
        "anchor_types": dict(Counter(r["top_paper_types"][0] for r in big)),
        "anchors": [r["top_paper"] for r in big],
    }

    # -- impact by contribution type (reviewer CLM4): citations RECEIVED, not references made
    core_pr = nx.pagerank(sub)  # PageRank inside the review corpus
    types = sorted({t for n in core for t in g.nodes[n]["types"]})
    total_in = sum(sub.in_degree(n) for n in core) or 1
    imp = {}
    for t in types:
        ps = [n for n in core if t in g.nodes[n]["types"] and und.degree(n) > 0]
        rank = sorted(ps, key=lambda n: -sub.in_degree(n))
        imp[t] = {
            "papers_with_citation_data": len(ps),
            "median_references_out": statistics.median(g.out_degree(n) for n in ps),
            "median_citing_works_in": statistics.median(g.in_degree(n) for n in ps),
            "median_citations_from_corpus": statistics.median(sub.in_degree(n) for n in ps),
            "mean_citations_from_corpus": statistics.mean(sub.in_degree(n) for n in ps),
            "share_of_corpus_citations_received": sum(sub.in_degree(n) for n in ps) / total_in,
            "share_of_papers": len(ps) / sum(1 for n in core if und.degree(n) > 0),
            "median_references_to_corpus": statistics.median(sub.out_degree(n) for n in ps),
            "top_by_corpus_citations": [(g.nodes[n]["label"], sub.in_degree(n)) for n in rank[:5]],
        }
    top20 = sorted((n for n in core if und.degree(n) > 0), key=lambda n: -sub.in_degree(n))[:20]
    out["impact_by_type"] = imp
    out["top20_corpus_citations_by_type"] = dict(Counter(g.nodes[n]["types"][0] for n in top20))
    out["top20_corpus_citations"] = [(g.nodes[n]["label"], "/".join(g.nodes[n]["types"]), sub.in_degree(n)) for n in top20]
    out["top10_corpus_pagerank"] = [(g.nodes[n]["label"], "/".join(g.nodes[n]["types"]), round(core_pr[n], 4))
                                    for n in sorted(core, key=lambda n: -core_pr[n])[:10]]
    out["top10_out_degree"] = [(g.nodes[n]["label"], "/".join(g.nodes[n]["types"]), g.out_degree(n))
                               for n in sorted(core, key=lambda n: -g.out_degree(n))[:10]]

    (HERE / "global_structure.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "community_table"}, indent=1))
    for r in rows:
        print(r["community"], r["size"], r["review_papers"], r["top_paper_types"], r["top_paper_in_degree"],
              r["top_paper"][:60], r["review_paper_types"])


if __name__ == "__main__":
    main()
