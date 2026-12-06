"""Make the citation network readable: rewrite data.json from data_original.json (the output of
build_network.py, kept untouched).

    python relayout.py [--bib ../00_corpus/corpus.bib] [--recompute-layout]

- force-directed layout of the connected part (cached in layout.json: computing it takes ~7 min);
- review papers without citation data go in a compact grid under the network instead of a huge
  ring that forced the whole view to zoom out;
- labels of the review papers follow the v1 convention: ShortTitle_Year, or FirstAuthor_Year when
  the paper has no short title (authors read from the review .bib, matched on DOI then title);
- adds "Cited by review papers" (citations coming from the corpus) for the size selector;
- edges become thin, semi-transparent straight lines (coloured only between two review papers),
  grey neighbour works are drawn lighter and review papers are drawn on top.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
from collections import Counter
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
SRC = HERE / "data_original.json"
DST = HERE / "data.json"
LAYOUT = HERE / "layout.json"
GREY = "rgb(220,220,220)"
# review papers absent from the .bib (normalised title prefix -> label without year)
OVERRIDES = {"asystematicreviewofrelationextractiontask": "Ringwald"}


def norm_doi(d: str) -> str:
    d = (d or "").strip().lower()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", d)


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def read_bib(path: Path) -> list[dict]:
    entries = []
    for chunk in re.split(r"\n(?=@)", path.read_text(encoding="utf-8")):
        fields = {}
        for m in re.finditer(r"^\s*(\w+)\s*=\s*\{(.*?)\},?\s*$", chunk, flags=re.M):
            fields[m.group(1).lower()] = m.group(2).replace("{", "").replace("}", "").strip()
        if fields:
            entries.append(fields)
    return entries


def surname(authors: str) -> str:
    first = re.split(r"\s+and\s+", authors.strip())[0].strip()
    name = first.split(",")[0] if "," in first else first.split()[-1] if first.split() else ""
    return re.sub(r"[^\w\-]", "", name)


def layout(nodes, g) -> dict:
    connected = [n["id"] for n in nodes if g.degree(n["id"]) > 0]
    init = {n["id"]: (n["x"] / 300.0, n["y"] / 300.0) for n in nodes if g.degree(n["id"]) > 0}
    pos = nx.spring_layout(g.subgraph(connected), pos=init, k=2.2 / math.sqrt(len(connected)),
                           iterations=150, seed=13, weight=None)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    scale = 1000.0 / max(max(xs) - min(xs), max(ys) - min(ys))
    return {n: [round((x - cx) * scale, 2), round((y - cy) * scale, 2)] for n, (x, y) in pos.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bib", type=Path, default=HERE.parent / "00_corpus" / "corpus.bib")
    ap.add_argument("--recompute-layout", action="store_true")
    a = ap.parse_args()

    # data.json fresh from build_network.py (not yet processed) becomes the new source
    if not SRC.exists() or "Cited by review papers" not in DST.read_text(encoding="utf-8")[:20000]:
        shutil.copyfile(DST, SRC)
    data = json.loads(SRC.read_text(encoding="utf-8"))
    nodes, edges = data["nodes"], data["edges"]
    byid = {n["id"]: n for n in nodes}
    core = {n["id"] for n in nodes if n["color"] != GREY}

    g = nx.Graph()
    g.add_nodes_from(byid)
    g.add_edges_from((e["source"], e["target"]) for e in edges if e["source"] != e["target"])

    # ---- layout
    if LAYOUT.exists() and not a.recompute_layout:
        pos = {k: v for k, v in json.loads(LAYOUT.read_text(encoding="utf-8")).items()}
        connected_ids = {n for n in g if g.degree(n) > 0}
        pos = {n: p for n, p in pos.items() if n in connected_ids}
        # works absent from the cached layout (e.g. the items exclude_papers.py removes afterwards,
        # on a rebuild from scratch): placed at the centre of their neighbours
        for n in sorted(connected_ids - set(pos), key=int):
            near = [pos[m] for m in g[n] if m in pos] or [[0.0, 0.0]]
            pos[n] = [round(sum(p[0] for p in near) / len(near), 2), round(sum(p[1] for p in near) / len(near), 2)]
    else:
        pos = layout(nodes, g)
    lonely = sorted((n for n in g if g.degree(n) == 0), key=lambda n: byid[n]["attributes"]["title"])
    if lonely:  # compact grid below the network
        bottom = max(p[1] for p in pos.values())
        cols = math.ceil(math.sqrt(len(lonely) * 3))
        step = 22.0
        for i, n in enumerate(lonely):
            pos[n] = [round(-(cols - 1) * step / 2 + (i % cols) * step, 2), round(bottom + 60 + (i // cols) * step, 2)]
    LAYOUT.write_text(json.dumps(pos), encoding="utf-8")

    # ---- labels of the review papers: ShortTitle_Year or FirstAuthor_Year
    bib = read_bib(a.bib) if a.bib.exists() else []
    by_doi = {norm_doi(b["doi"]): b for b in bib if b.get("doi")}
    by_title = {norm_title(b.get("title", "")): b for b in bib if b.get("title")}
    labels, missing = {}, []
    for nid in core:
        n = byid[nid]
        at = n["attributes"]
        year = at.get("year") or ""
        lab = (n["label"] or "").strip()
        short = lab if lab.upper() not in ("", "NA", "NAN") and not norm_title(at.get("title", "")).startswith(norm_title(lab)) else ""
        if not short:
            b = by_doi.get(norm_doi(at.get("url", ""))) or by_title.get(norm_title(at.get("title", "")))
            if b and b.get("author"):
                short = surname(b["author"])
                year = year or b.get("year", "")
        if not short:
            short = next((v for k, v in OVERRIDES.items() if norm_title(at.get("title", "")).startswith(k)), "")
        if not short:
            missing.append(at.get("title", nid))
            short = " ".join(at.get("title", nid).split()[:3])
        labels[nid] = f"{short}_{year}" if year else short
    dup = Counter(labels.values())
    seen = Counter()
    for nid in sorted(labels, key=lambda i: byid[i]["attributes"].get("title", "")):
        lab = labels[nid]
        if dup[lab] > 1:
            seen[lab] += 1
            labels[nid] = lab + "abcdefghijklmnopqrstuvwxyz"[seen[lab] - 1]

    # ---- citations from the review papers (edge source cites edge target)
    corpus_in = Counter(e["target"] for e in edges if e["source"] in core and e["source"] != e["target"])

    # ---- nodes (review papers last so they are drawn on top)
    for n in nodes:
        nid = n["id"]
        n["x"], n["y"] = pos[nid]
        at = n["attributes"]
        at["Cited by review papers"] = str(corpus_in.get(nid, 0))
        if nid in core:
            n["label"] = labels[nid]
            n["size"] = round(3 + 2.2 * math.log1p(int(at["In-Degree"])), 2)
        else:
            n["size"] = round(0.6 + 0.7 * math.log1p(int(at["In-Degree"])), 2)
            n["color"] = "rgb(200,200,200)"
    nodes.sort(key=lambda n: n["id"] in core)

    # ---- edges
    for e in edges:
        if e["source"] in core and e["target"] in core:
            e["color"] = byid[e["source"]]["color"].replace("rgb(", "rgba(").replace(")", ",0.55)")
        else:
            e["color"] = "rgba(150,150,150,0.10)"
        e["size"] = 1.0

    DST.write_text(json.dumps({"nodes": nodes, "edges": edges}), encoding="utf-8")
    print(f"{len(nodes)} nodes, {len(lonely)} isolated review papers in a grid, {len(core)} review papers labelled; "
          f"{len(missing)} without author/short title:")
    for t in missing:
        print("  -", t)


if __name__ == "__main__":
    main()
