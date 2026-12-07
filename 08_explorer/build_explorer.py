"""Build explorer.html: the citation network and the performances reported by the papers,
in one self-contained page (data, styles and scripts inlined: it opens as a local file).

    python -I build_explorer.py          # standard library only

Inputs (all in this repository):

- ../04_citation_network/data.json        backbone network: review papers + works linked to 2+ of them
- ../04_citation_network/data_core.json   notices of the review papers and the V7 annotation grid
- ../07_benchmarks/data/results_records.jsonl, results_decisions.jsonl
                                          scores read from the papers' tables (SciLEx Results tab), with the
                                          decisions of the review: the system names cleaned by
                                          ../07_benchmarks/00_clean_records.py are applied, the rows it
                                          left out are dropped
- ../07_benchmarks/data/results_papers.csv year and title of the papers reporting scores
- template.html, explorer.css, explorer.js, ../04_citation_network/css/scilex.css, js/d3.min.js

The page has two views: the network (as explore.html, with the SciLEx filters and notices) and
the performances board of SciLEx (scilex/gui/components/results_board.py): pick a dataset and/or
a model; only scores of the same dataset, metric, split and setting are compared.
"""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
NET = HERE.parent / "04_citation_network"
BENCH = HERE.parent / "07_benchmarks" / "data"
GREY = "cited or citing work"
CHECKED = {"kept", "corrected"}
TYPE_NAMES = {"model": "Model or Method", "dataset": "Dataset",
              "survey": "Review or State of the art", "benchmark": "Benchmark"}


def network() -> dict:
    data = json.loads((NET / "data.json").read_text(encoding="utf-8"))
    core = json.loads((NET / "data_core.json").read_text(encoding="utf-8"))
    notice = {n["id"]: n["notice"] for n in core["nodes"]}
    papers, works, index = [], {"doi": [], "x": [], "y": [], "indeg": []}, {}
    review = [n for n in data["nodes"] if n["attributes"]["origin"] != GREY]
    others = [n for n in data["nodes"] if n["attributes"]["origin"] == GREY]
    for n in review:
        a = n["attributes"]
        index[n["id"]] = len(papers)
        papers.append({
            "label": n["label"], "x": round(n["x"], 1), "y": round(n["y"], 1),
            "indeg": int(a["In-Degree"]), "outdeg": int(a["Out-Degree"]),
            "in_corpus": int(a.get("Cited by review papers", 0)), "pagerank": float(a["PageRank"]),
            "origin": a["origin"],
            "notice": notice.get(n["id"]) or {
                "key": "", "title": a["title"], "authors": "", "year": a["year"], "venue": "", "itemType": "",
                "types": [TYPE_NAMES.get(t, t) for t in a["typeofpaper"].split("/")], "access": "unknown", "code": False, "doi": "",
                "links": [], "collections": [], "assigned": [], "validated": [], "counts": [], "abstract": "",
                "tags": []},
        })
    for n in others:
        index[n["id"]] = len(papers) + len(works["doi"])
        url = n["attributes"]["url"]
        works["doi"].append(url.split("doi.org/", 1)[1] if "doi.org/" in url else n["label"])
        works["x"].append(round(n["x"], 1))
        works["y"].append(round(n["y"], 1))
        works["indeg"].append(int(n["attributes"]["In-Degree"]))
    edges = []
    for e in data["edges"]:
        if e["source"] != e["target"]:
            edges += [index[e["source"]], index[e["target"]]]
    print(f"network: {len(papers)} review papers, {len(works['doi'])} cited or citing works, {len(edges) // 2} citations")
    return {"grid": core["grid"], "papers": papers, "works": works, "edges": edges}


def results() -> dict:
    """The usable scores, as SciLEx's results_board.entries: corrections applied, rejected ones dropped."""
    decisions = {}
    path = BENCH / "results_decisions.jsonl"
    if path.exists():
        for line in path.open(encoding="utf-8"):
            d = json.loads(line)
            decisions[d["id"]] = d
    info = {r["paper_key"]: r for r in csv.DictReader((BENCH / "results_papers.csv").open(encoding="utf-8"))}
    tables = {name: {} for name in ("papers", "systems", "datasets", "metrics", "splits", "settings")}

    def code(name: str, value: str) -> int:
        return tables[name].setdefault(value, len(tables[name]))

    # one record per id (the latest extraction replaces an older one, as in SciLEx)
    records = {}
    for line in (BENCH / "results_records.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        records[r["id"]] = r
    rows, dropped, corrected = [], 0, 0
    for r in records.values():
        d = decisions.get(r["id"], {})
        if d.get("outcome") == "rejected":
            dropped += 1
            continue
        corrected += bool(d.get("fields"))
        r.update(d.get("fields") or {})
        try:
            value = float(r.get("value"))
        except (TypeError, ValueError):
            dropped += 1
            continue
        rows.append([
            code("papers", r["paper_key"]), code("systems", str(r.get("system") or "").strip() or "?"),
            int(bool(r.get("proposed"))), code("datasets", str(r.get("dataset") or "").strip()),
            code("metrics", str(r.get("metric") or "").strip()), code("splits", str(r.get("split") or "").strip()),
            code("settings", str(r.get("setting") or "").strip()), value, int(r.get("table", 0)),
            int(r.get("source", "latex") == "pdf"), int(d.get("outcome") in CHECKED),
        ])
    out = {name: list(t) for name, t in tables.items() if name != "papers"}
    out["papers"] = [{"key": k, "title": info.get(k, {}).get("title", ""), "year": info.get(k, {}).get("year", "")}
                     for k in tables["papers"]]
    out["rows"] = rows
    unnamed = sum(out["systems"][row[1]] == "?" for row in rows)
    print(f"results: {len(rows)} scores from {len(out['papers'])} papers ({dropped} rejected or not numeric, "
          f"{corrected} corrected, {unnamed} without a system name)")
    return out


def main() -> None:
    data = network()
    data["res"] = results()
    data["built"] = date.today().isoformat()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (HERE / "template.html").read_text(encoding="utf-8")
    parts = {
        "/*__CSS__*/": (NET / "css" / "scilex.css").read_text(encoding="utf-8")
        + (HERE / "explorer.css").read_text(encoding="utf-8"),
        "/*__D3__*/": (NET / "js" / "d3.min.js").read_text(encoding="utf-8").replace("</script", "<\\/script"),
        "/*__APP__*/": (HERE / "explorer.js").read_text(encoding="utf-8"),
        "/*__DATA__*/": payload,
    }
    for mark, text in parts.items():
        if page.count(mark) != 1:
            raise SystemExit(f"template.html: {mark} expected once")
        page = page.replace(mark, text)
    out = HERE / "explorer.html"
    out.write_text(page, encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
