"""Family tree of the biomedical and scientific dataset papers (Section 5, Figure fig:biosci_fam_tree).

    python 04_family_tree_biosci.py      # after 01_dataset_analysis.py; standard library only

Reads outputs/dataset_papers.csv (domain group, year, text source, DERIVED_FROM, adoption, origin)
and writes outputs/fig_family_biosci.tex, a standalone TikZ picture (compile with pdflatex, or
\\input the body). Datasets are placed by year on a timeline, in one lane per kind of text;
an arrow goes from the dataset(s) a paper extends, corrects or re-uses (DERIVED_FROM) to the
paper. Parents that are not papers of the review are drawn dashed, just before their first child.

DERIVED_LATE: links added to the review's Zotero group on 2026-11-19 (03_push_corrections.py),
after the release export used by 01_dataset_analysis.py; drop them once the release is re-exported.
"""

from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
GROUPS = ("Biomedical", "Scientific")
DERIVED_LATE = {"SciERC": ["SemEval2017Task10", "SemEval2018Task7"], "BiodiViz": ["BiodivNERE"],
                "CliJapRel": ["MedTxtCR"]}
LABEL = {"RafGraph-XL": "RadGraph-XL", "N-ary (Peng)": "N-ary", "GDA (RENET)": "GDA",
         "CliJapRel": "Japanese case reports", "SemEval-2018 T7": "SemEval-2018 T7",
         "BioRelEx 1.0": "BioRelEx", "Clinical TempEval": "Clinical TempEval 2016"}
# parents named in DERIVED_FROM -> display name; same node as a corpus paper when it is one
PARENT = {"SCIERC": "SciERC", "SemEval2018Task7": "SemEval-2018 T7", "SemEval2017Task10": "SemEval-2017 T10",
          "ACL-RelAcS": "ACL RelAcS", "ACLRD-TEC2.0": "ACL RD-TEC 2.0", "ClinicalTempEval2015": "Clinical TempEval 2015",
          "THYME": "THYME", "RadGraph-1.0": "RadGraph", "WLP": "WLP", "BiodivNERE": "BiodivNERE",
          "MedTxtCR": "MedTxt-CR", "CMeIE-V2": "CMeIE-V2", "DuIE2.0": "DuIE 2.0", "BBT-FinRE": "BBT-FinRE",
          "PolymerAbstracts": "Polymer abstracts", "ChemProt2.0": "ChemProt 2.0", "BioRED": "BioRED"}
LANES = [  # (name, test on a paper row)
    ("Biomedical literature\n(PubMed abstracts)", lambda p: p["lane"] == "lit"),
    ("Clinical text", lambda p: p["lane"] == "clin"),
    ("Other life-science\ntext", lambda p: p["lane"] == "other"),
    ("Scientific papers", lambda p: p["lane"] == "sci"),
]
LANE_OF = {"Clinical TempEval": "clin", "CliJapRel": "clin", "RafGraph-XL": "clin",
           "WNUT-2020": "other", "BiodiViz": "other", "FREDC": "other"}
ROW_H, LANE_GAP, GAP = 0.72, 0.3, 0.35  # cm


def xpos(year: float) -> float:
    """Timeline (cm): years before 2012 compressed (0.22 cm/year), then 0.95 cm/year."""
    return (min(year, 2012) - 2001) * 0.22 + max(year - 2012, 0) * 0.95


def width(text: str) -> float:
    return 0.115 * len(text) + 0.45  # rough width of a \scriptsize node (cm)


def main() -> None:
    rows = [r for r in csv.DictReader((OUT / "dataset_papers.csv").open(encoding="utf-8")) if r["group"] in GROUPS]
    papers = {}
    for r in rows:
        derived = [d for d in r["DERIVED_FROM"].split("|") if d] + DERIVED_LATE.get(r["label"], [])
        lane = "sci" if r["group"] == "Scientific" else LANE_OF.get(r["label"], "lit")
        name = LABEL.get(r["label"], r["label"])
        papers[name] = {"name": name, "year": int(r["year"]), "lane": lane, "adoption": int(r["adoption"] or 0),
                        "added": r["origin"] == "added", "parents": [PARENT.get(d, d) for d in dict.fromkeys(derived)],
                        "ext": False, "cite": r["cite"]}
    # Layout: one row per lineage (chain), read left to right: [outside parents] -> dataset -> derivatives.
    # Parents outside the review are merged in one dashed node per child. Years before 2012 are compressed.
    for p in papers.values():
        p["ext_parents"] = [q for q in p["parents"] if q not in papers]
        p["int_parents"] = [q for q in p["parents"] if q in papers]
        p["children"] = []
    for p in papers.values():
        for q in p["int_parents"]:
            papers[q]["children"].append(p["name"])
    for p in papers.values():
        p["label"] = f"{p['name']} {p['year'] % 100:02d}"
        p["w"] = width(p["label"]) + (0.25 if p["adoption"] else 0)

    def chain(root):  # root, then its descendants by year
        out, todo = [], [root]
        while todo:
            n = todo.pop(0)
            if n not in out:
                out.append(n)
                todo += sorted(papers[n]["children"], key=lambda c: papers[c]["year"])
        return out

    def free(placed, row, start, end):
        return all(not (r == row and not (end + 0.15 <= s0 or start >= e0 + 0.15)) for r, s0, e0 in placed)

    roots = sorted((n for n, p in papers.items() if not p["int_parents"]), key=lambda n: papers[n]["year"])
    ext_nodes, y, lane_boxes = [], 0.0, []
    for lane_name, test in LANES:
        chains = [chain(r) for r in roots if test(papers[r])]
        placed = []  # (row, start, end)
        for ch in chains:
            items, cursor = [], None
            for n in ch:
                p = papers[n]
                ext = ", ".join(p["ext_parents"])
                x = xpos(p["year"])
                if cursor is not None:
                    x = max(x, cursor + GAP)
                if ext and n != ch[0]:
                    # outside parent of a dataset that also has a parent in the review: row above
                    items.append(("above", n, ext, x - 0.3, width(ext)))
                elif ext:
                    items.append(("ext", n, ext, x - GAP - width(ext), width(ext)))
                p["x"] = x
                cursor = x + p["w"]
                items.append(("ds", n, None, x, p["w"]))
            start = min(it[3] for it in items if it[0] != "above")
            end = max(it[3] + it[4] for it in items if it[0] != "above")
            above = [it for it in items if it[0] == "above"]
            row = 0
            while True:
                ok = free(placed, row, start, end) and all(
                    row >= 1 and free(placed, row - 1, it[3], it[3] + it[4]) for it in above)
                if ok:
                    break
                row += 1
            placed.append((row, start, end))
            for it in above:
                placed.append((row - 1, it[3], it[3] + it[4]))
            for kind, n, ext, x, w in items:
                if kind == "ds":
                    papers[n]["row"] = row
                else:
                    ext_nodes.append({"child": n, "label": ext, "x": x,
                                      "row": row - 1 if kind == "above" else row, "lane_top": y})
        nrows = max([r for r, _, _ in placed] + [0]) + 1
        for ch in chains:
            for n in ch:
                papers[n]["y"] = -(y + (papers[n]["row"] + 0.5) * ROW_H)
        for e in ext_nodes:
            if e["lane_top"] == y:
                e["y"] = -(y + (e["row"] + 0.5) * ROW_H)
        lane_boxes.append((lane_name, y, y + nrows * ROW_H))
        y += nrows * ROW_H + LANE_GAP

    xmax = xpos(2026.9)
    L = [
        "% Generated by supplementary_files/dataset_analysis/04_family_tree_biosci.py -- do not edit by hand.",
        r"\documentclass[tikz,border=3pt]{standalone}", r"\usepackage[T1]{fontenc}", r"\usepackage{lmodern}",
        r"\usetikzlibrary{arrows.meta}",
        r"\definecolor{firstv}{RGB}{104,173,54}", r"\definecolor{addedv}{RGB}{255,116,62}",
        r"\begin{document}",
        r"\begin{tikzpicture}[font=\sffamily\scriptsize, >={Stealth[length=1.6mm]},",
        r"  ds/.style={draw=black!65, rounded corners=1.5pt, inner sep=2pt, minimum height=4.6mm, anchor=west},",
        r"  first/.style={ds, fill=firstv!18}, added/.style={ds, fill=addedv!20},",
        r"  ext/.style={ds, draw=black!45, dashed, text=black!65, fill=white},",
        r"  link/.style={->, black!55, line width=0.5pt}]",
    ]
    for name, top, bottom in lane_boxes:
        L.append(rf"\fill[black!3] (-2.7,{-top:.2f}) rectangle ({xmax:.2f},{-bottom:.2f});")
        label = name.replace("\n", r"\\")
        L.append(rf"\node[align=right, anchor=east, font=\sffamily\scriptsize\bfseries, text=black!70] "
                 rf"at (-0.15,{-(top + bottom) / 2:.2f}) {{{label}}};")
    bottom = lane_boxes[-1][2]
    for yr in (2002, 2007, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026):
        x = xpos(yr)
        L.append(rf"\draw[black!15] ({x:.2f},0) -- ({x:.2f},{-bottom:.2f});")
        L.append(rf"\node[anchor=north, text=black!60] at ({x:.2f},{-bottom - 0.05:.2f}) {{{yr}}};")
    L.append(rf"\node[anchor=north, text=black!45, font=\sffamily\tiny] at ({xpos(2007):.2f},{-bottom - 0.4:.2f}) "
             r"{(years before 2012 compressed)};")
    ids = {}
    for i, p in enumerate(sorted(papers.values(), key=lambda p: p["x"])):
        ids[p["name"]] = f"n{i}"
        style = "added" if p["added"] else "first"
        text = p["label"].replace("&", r"\&")
        if p["adoption"]:
            text += rf"\,\textbf{{\tiny[{p['adoption']}]}}"
        L.append(rf"\node[{style}] ({ids[p['name']]}) at ({p['x']:.2f},{p['y']:.2f}) {{{text}}};")
    for j, e in enumerate(ext_nodes):
        L.append(rf"\node[ext] (e{j}) at ({e['x']:.2f},{e['y']:.2f}) {{{e['label']}}};")
        child = ids[e["child"]]
        if abs(e["y"] - papers[e["child"]]["y"]) < 0.01:
            L.append(rf"\draw[link] (e{j}.east) -- ({child}.west);")
        else:
            L.append(rf"\draw[link] (e{j}.south) -- (e{j}.south |- {child}.north);")
    for p in papers.values():
        for q in p["int_parents"]:
            a, b = ids[q], ids[p["name"]]
            L.append(rf"\draw[link] ({a}.east) -- ({b}.west);" if papers[q]["y"] == p["y"]
                     else rf"\draw[link] ({a}.east) to[out=0, in=180] ({b}.west);")
    ly = -bottom - 0.95
    L += [rf"\node[first] at (-2.6,{ly:.2f}) {{first version}};",
          rf"\node[added] at (-0.6,{ly:.2f}) {{added by the revision}};",
          rf"\node[ext] at (2.45,{ly:.2f}) {{outside the review}};",
          rf"\node[anchor=west, text=black!70] at (4.9,{ly:.2f}) {{YY: year;~[n]: model or benchmark papers of the "
          r"review using it;~arrow: derived from};",
          r"\end{tikzpicture}", r"\end{document}", ""]
    (OUT / "fig_family_biosci.tex").write_text("\n".join(L), encoding="utf-8")
    print(f"{len(papers)} datasets, {len(ext_nodes)} nodes of outside parents, "
          f"{sum(len(p['parents']) for p in papers.values())} links")

if __name__ == "__main__":
    main()
