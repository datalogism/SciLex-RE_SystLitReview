"""Family trees of the encyclopedic, news, and biomedical / scientific RE datasets (Section 5).

    python 04_family_trees.py      (needs matplotlib)

Nodes: the encyclopedic dataset papers of the release (plus RELD, and KILT and Text2KGBench-LettrIA from the Benchmark collection); only papers of the release are drawn, placed by publication year. Colour = annotation strategy, from the V7 code
MANUAL_ANNOTATION (Full / Partial / 0), as in the first version's figure; grey = not yet coded.
Thick border = added by the revision. Edges = lineage: the V7 code DERIVED_FROM when present, else
the knowledge base / text source the dataset is built from (KB_SOURCE, TEXT_SOURCE) or the lineage
stated in the dataset paper. Writes outputs/figures/fig_family_encyclopedic.pdf/.png.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

STYLE = {  # face, edge: tints of the article palette (figstyle.TINT)
    "text": figstyle.TINT["ref"], "kg": figstyle.TINT["s2"], "llm": figstyle.TINT["main"],
    "0": figstyle.TINT["other"], "Partial": figstyle.TINT["s4"], "Full": figstyle.TINT["s3"],
    "nc": ("#F0EEEA", "#A8A096"), "out": ("#FFFFFF", "#A8A096"),
}
LEGEND = [("text", "Text source"), ("kg", "Knowledge graph"), ("llm", "LLM (parametric knowledge)"),
          ("0", "No manual annotation"), ("Partial", "Partial manual annotation"),
          ("Full", "Full manual annotation"), ("nc", "Not yet coded")]

# Size line of each box. Datasets: order of magnitude of documents (NB_DOC), else sentences/instances
# (NB_SENT), from the V7 codes (outputs/dataset_papers.csv, implausible codes already left out).
# Text sources: their own size (English Wikipedia statistics, 2025; NYT Annotated Corpus, LDC2008T19,
# Sandhaus 2008; Reuters RCV1, Lewis et al. 2004; PubMed, NLM 2024).
SOURCE_SIZE = {"Wikipedia": "≈7·10⁶ EN articles", "NYT corpus": "1.8·10⁶ articles",
               "Reuters RCV1": "8·10⁵ stories", "PubMed": "≈3.7·10⁷ citations"}
ALIAS = {"LifelongFewRel": "LIFELONGSIMPLEQUESTIONS/LIFELONGFEWREL", "German Biogr.": "GDSMRE",
         "WIKI-NRE": "WIKI-NRE/GEO-NRE", "ChemProt 3.0": "ChemProt", "GDA": "GDA (RENET)",
         "BioRelEx": "BioRelEx 1.0", "Clin. TempEval": "Clinical TempEval", "RadGraph-XL": "RafGraph-XL",
         "Japanese CR": "CliJapRel"}
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _sizes() -> dict[str, str]:
    import csv
    import re
    k = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    out = {}
    path = OUT.parent / "dataset_papers.csv"
    for r in csv.DictReader(path.open(encoding="utf-8")):
        doc, sent = r["NB_DOC"].split("|")[0], r["NB_SENT"].split("|")[0]
        out[k(r["label"])] = (f"10{doc.translate(SUP)} docs" if doc else
                              f"10{sent.translate(SUP)} sent." if sent else "")
    return out


SIZES = _sizes()


def size_line(label: str) -> str:
    import re
    if label in SOURCE_SIZE:
        return SOURCE_SIZE[label]
    k = re.sub(r"[^a-z0-9]", "", ALIAS.get(label, label).lower())
    return SIZES.get(k, "")

# id: (label, year, x position, row, style, added_by_revision). x is the year, shifted when two
# boxes would overlap; one branch per row, so that a horizontal line always means lineage.
N = {
    "FB": ("Freebase", 2007, 2007, 0, "kg", 0), "WikiGraphs": ("WikiGraphs", 2021, 2021, 0, "0", 0),
    "DocRED": ("DocRED", 2019, 2019, 2, "Partial", 0), "ReDocRED": ("Re-DocRED", 2022, 2022, 2, "Full", 0),
    "Re2DocRED": ("Re2-DocRED", 2026, 2026, 2, "Partial", 1),
    "DocREDFE": ("DocRED-FE", 2023, 2023, 3, "Full", 0), "CodRED": ("CodRED", 2021, 2021.3, 4, "Full", 0),
    "FREDo": ("FREDo", 2022, 2022, 5, "Full", 1),
    "FewRel2": ("FewRel 2.0", 2019, 2020.3, 6, "Full", 0),
    "FewRel": ("FewRel", 2018, 2018, 7, "Full", 0),
    "METAFewRel": ("Meta-FewRel", 2024, 2024, 7, "Partial", 1),
    "Lifelong": ("LifelongFewRel", 2019, 2020.3, 8, "0", 0),
    "WIKIKB": ("WIKI-KB", 2017, 2017, 9, "Partial", 0), "WIKIZSL": ("WIKI-ZSL", 2021, 2021, 9, "0", 0),
    "Bio": ("Biographical", 2022, 2022, 10, "Partial", 0),
    "GDSMRE": ("German Biogr.", 2024, 2024.6, 10, "Partial", 1),
    "WIKINRE": ("WIKI-NRE", 2019, 2019, 11, "0", 0),
    "WD": ("Wikidata", 2012, 2012, 12, "kg", 0), "HyperRED": ("HyperRED", 2022, 2022, 12, "Full", 0),
    "XWikiRE": ("X-WikiRE", 2019, 2019, 13, "0", 0),
    "WDV": ("WDV", 2022, 2022, 14, "Partial", 0),
    "RELD": ("RELD", 2023, 2023, 15, "Partial", 0),
    "TREx": ("T-REx", 2018, 2018, 16, "Partial", 0), "REBEL": ("REBEL", 2021, 2021, 16, "0", 0),
    "REDFM": ("REDFM", 2023, 2023.3, 16, "Partial", 0),
    "KILT": ("KILT", 2020, 2020.5, 17, "Partial", 0), "KnowNet": ("KnowledgeNet", 2019, 2020.5, 18, "Full", 0),
    "TEKGEN": ("TEKGEN", 2021, 2021, 19, "Partial", 0),
    "WP": ("Wikipedia", 2001, 2001, 20, "text", 0),
    "T2KG": ("Text2KGBench", 2023, 2023.3, 20, "Partial", 0), "Kastor": ("Kastor 2.0", 2025, 2025.6, 20, "Partial", 1),
    "DBP": ("DBpedia", 2007, 2007, 21, "kg", 0), "WebNLG": ("WebNLG", 2017, 2017, 21, "Partial", 0),
    "WebNLGDBP": ("WebNLG++", 2026, 2026, 21, "Partial", 1),
    "LettrIA": ("T2KG-LettrIA", 2025, 2025.6, 19, "Full", 1),
    "WebNLGplus": ("WebNLG+", 2020, 2020, 22, "Partial", 1),
    "WebNLGIT": ("WebNLG-IT", 2025, 2025, 23, "0", 1),
    "GenWiki": ("GenWiki", 2020, 2020, 24, "Partial", 0), "HacRED": ("HacRED", 2021, 2021, 25, "Partial", 0),
    "WikiBio": ("WikiBio", 2016, 2016, 26, "0", 0), "WikiGen": ("WikiGen", 2019, 2019, 26, "0", 0),
    "GoogleRE": ("GoogleRE", 2015, 2015, 27, "Partial", 0), "GDS": ("GDS", 2018, 2018, 27, "Full", 0),
    "MAVENERE": ("MAVEN-ERE", 2022, 2022, 28, "Partial", 0), "WIKIEV": ("WIKI-EVENTS", 2021, 2021, 29, "Full", 0),
    "AREEj": ("AREEj", 2024, 2024, 30, "Partial", 1),
    "LLM": ("LLMs", None, 2023, 31.5, "llm", 0), "LLMpedia": ("LLMpedia", 2026, 2026, 31, "0", 1),
    "GPTKB": ("GPTKB 2.0", 2026, 2026, 32, "0", 1),
}
E = [  # parent -> child
    ("WP", "FB"), ("WP", "DBP"), ("WP", "WD"),
    ("FB", "WikiGraphs"),
    ("WD", "DocRED"), ("DocRED", "ReDocRED"), ("ReDocRED", "Re2DocRED"), ("DocRED", "DocREDFE"),
    ("DocRED", "CodRED"), ("DocRED", "FREDo"),
    ("WD", "FewRel"), ("FewRel", "FewRel2"), ("FewRel", "Lifelong"), ("FewRel", "METAFewRel"),
    ("WD", "WIKIKB"), ("WIKIKB", "WIKIZSL"), ("WD", "Bio"), ("Bio", "GDSMRE"),
    ("WD", "WIKINRE"), ("WD", "HyperRED"), ("WD", "XWikiRE"), ("WD", "WDV"), ("WD", "TEKGEN"),
    ("TEKGEN", "T2KG"), ("WebNLG", "T2KG"), ("T2KG", "Kastor"), ("T2KG", "LettrIA"), ("WD", "RELD"),
    ("WD", "TREx"), ("TREx", "REBEL"), ("REBEL", "REDFM"), ("TREx", "KILT"), ("TREx", "KnowNet"),
    ("DBP", "WebNLG"), ("WebNLG", "WebNLGDBP"), ("WebNLG", "WebNLGplus"), ("WebNLG", "WebNLGIT"), ("WebNLG", "GenWiki"), ("DBP", "HacRED"),
    ("WP", "WikiBio"), ("WikiBio", "WikiGen"), ("WP", "GoogleRE"), ("GoogleRE", "GDS"),
    ("WP", "MAVENERE"), ("WP", "WIKIEV"), ("WP", "AREEj"),
    ("LLM", "LLMpedia"), ("LLM", "GPTKB"),
]
W, H = 1.9, 0.72  # box size (years, rows)
X0, X1 = 1999.6, 2027.3


def main() -> None:
    draw("fig_family_encyclopedic", N, E, height=17)
    draw("fig_family_news", NEWS, NEWS_E, height=10.5)
    draw("fig_family_biosci", BIO, BIO_E, height=12.5, sections=BIO_SECTIONS)


def draw(name, N, E, height, sections=()) -> None:
    fig, ax = plt.subplots(figsize=(15, height))
    ymax = max(n[3] for n in N.values())
    for row, text in sections:
        ax.text(X0 - 0.2, row - 0.75, text, ha="left", va="center", fontsize=13, fontweight="bold", color="#5E5852")
    for y in (2005, 2010, 2015, 2020, 2025):
        ax.axvline(y, color="#C9C3BA", linestyle=(0, (4, 4)), linewidth=0.8, zorder=0)
        ax.text(y, -1.6, str(y), ha="center", va="bottom", fontsize=22, color="#2B2723")
    # edges: orthogonal, through a trunk just right of the parent
    for p, c in E:
        _, _, px, py, _, _ = N[p]
        _, _, cx, cy, _, _ = N[c]
        x_start, x_end = px + W / 2, cx - W / 2
        trunk = x_start + min(0.2, (x_end - x_start) / 2)
        ax.plot([x_start, trunk, trunk], [py, py, cy], color="#2B2723", linewidth=1.1, zorder=1,
                solid_joinstyle="miter")
        ax.annotate("", xy=(x_end, cy), xytext=(trunk, cy), zorder=1,
                    arrowprops=dict(arrowstyle="-|>", color="#2B2723", linewidth=1.1, mutation_scale=11,
                                    shrinkA=0, shrinkB=0))
    # nodes
    for label, year, x, y, st, added in N.values():
        face, edge = STYLE[st]
        size = ""  # sizes not shown (size_line kept for reference)
        text = label + (f"\n({year})" if year else "") + (f"\n{size}" if size else "")
        h = H + 0.2 * (text.count("\n") - 1)
        longest = max(len(line) for line in text.split("\n"))
        box = FancyBboxPatch((x - W / 2, y - h / 2), W, h, boxstyle="round,pad=0,rounding_size=0.12",
                             facecolor=face, edgecolor="#2B2723" if added else edge,
                             linewidth=2.6 if added else 1.4, linestyle="--" if st == "out" else "-", zorder=3)
        ax.add_patch(box)
        ax.text(x, y, text, ha="center", va="center", fontsize=9 if longest <= 13 else 7.8 if longest <= 16 else 6.8, zorder=4, color="#111111", linespacing=1.05)
    # timeline and legend
    ax.annotate("", xy=(X1, ymax + 1.2), xytext=(X0, ymax + 1.2),
                arrowprops=dict(arrowstyle="-|>", color="#111111", linewidth=2.2, mutation_scale=22))
    lx = X0 + 0.2
    used = {n[4] for n in N.values()}
    for i, (st, text) in enumerate([(s, t) for s, t in LEGEND if s in used]):
        face, edge = STYLE[st]
        col, rowl = i % 4, i // 4
        bx, by = lx + col * 7.0, ymax + 2.1 + rowl * 0.9
        ax.add_patch(FancyBboxPatch((bx, by - 0.28), 0.9, 0.56, boxstyle="round,pad=0,rounding_size=0.1",
                                    facecolor=face, edgecolor=edge, linewidth=1.4,
                                    linestyle="--" if st == "out" else "-"))
        ax.text(bx + 1.2, by, text, va="center", fontsize=11)
    bx, by = lx, ymax + 3.9
    ax.add_patch(FancyBboxPatch((bx, by - 0.28), 0.9, 0.56, boxstyle="round,pad=0,rounding_size=0.1",
                                facecolor="#ffffff", edgecolor="#2B2723", linewidth=2.6))
    ax.text(bx + 1.2, by, "Thick border: added by the revision", va="center", fontsize=11)
    ax.set_xlim(X0 - 0.3, X1 + 0.2)
    ax.set_ylim(ymax + 4.6, -2.0)
    ax.axis("off")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


# ---------- news datasets ----------
NEWS = {
    "Reuters": ("Reuters RCV1", None, 2000.6, 0, "text", 0), "CoNLL03": ("CoNLL03", 2003, 2003, 0, "Full", 0),
    "FRACAS": ("FRACAS", 2024, 2024, 1, "Full", 1),
    "LDC": ("LDC corpora", None, 2000.6, 2, "text", 0), "ACE": ("ACE", 2004, 2003.8, 2, "Full", 0),
    "TimeBank": ("TimeBank 1.2", 2006, 2006.3, 3, "Full", 0), "TempEval": ("TempEval-3", 2013, 2013, 3, "Partial", 0),
    "MATRES": ("MATRES", 2018, 2018, 4, "Full", 0),
    "CoNLL04": ("CoNLL04", 2004, 2004, 5, "Full", 0), "HiEve": ("HiEve", 2014, 2014, 5, "Full", 0),
    "NYT": ("NYT corpus", 2008, 2008.2, 6, "text", 0), "FB": ("Freebase", 2007, 2006.6, 7.5, "kg", 0),
    "NYT10": ("NYT10", 2010, 2010.5, 8, "0", 0), "NYTFB": ("NYT-FB", 2016, 2016, 8, "0", 0),
    "NYTMulti": ("NYT-Multi", 2018, 2018, 9, "0", 0), "NYTHRL": ("NYT11-HRL", 2019, 2019, 10, "Full", 0),
    "NYTH": ("NYT-H", 2020, 2020, 11, "Full", 0),
    "TACKBP": ("TAC-KBP 2015", 2015, 2015, 12, "Full", 0), "TACRED": ("TACRED", 2017, 2017.3, 12, "Full", 0),
    "TACREV": ("TACREV", 2020, 2020, 12, "Full", 0),
    "ReTACRED": ("Re-TACRED", 2021, 2021, 13, "Partial", 0), "FSL": ("FSL-TACRED", 2021, 2021, 14, "Full", 0),
    "WD": ("Wikidata", 2012, 2012, 16, "kg", 0), "CASIE": ("CASIE", 2020, 2020, 15, "Full", 0),
    "DWIE": ("DWIE", 2021, 2021, 16, "Full", 0), "UNER": ("UNER", 2024, 2024, 17, "Partial", 1),
}
NEWS_E = [("Reuters", "CoNLL03"), ("Reuters", "FRACAS"), ("LDC", "ACE"), ("LDC", "TimeBank"),
          ("TimeBank", "TempEval"), ("TimeBank", "MATRES"), ("NYT", "NYT10"), ("FB", "NYT10"),
          ("NYT10", "NYTFB"), ("NYT10", "NYTMulti"), ("NYT10", "NYTHRL"), ("NYT10", "NYTH"), ("FB", "TACKBP"),
          ("TACKBP", "TACRED"), ("TACRED", "TACREV"), ("TACRED", "ReTACRED"), ("TACRED", "FSL"),
          ("WD", "CASIE"), ("WD", "DWIE"), ("WD", "UNER")]

# ---------- biomedical and scientific datasets ----------
BIO = {
    "PubMed": ("PubMed", None, 2000.6, 4, "text", 0),
    "GENIA": ("GENIA", 2002, 2003.6, 0, "Full", 0), "ADE": ("ADE", 2012, 2012, 1, "Full", 0),
    "CDR": ("CDR", 2016, 2016, 2, "Full", 0), "ChemProt": ("ChemProt 3.0", 2016, 2016.5, 3, "0", 0),
    "Nary": ("N-ary (Peng)", 2017, 2017, 4, "0", 0), "GDA": ("GDA", 2019, 2019, 5, "0", 0),
    "BioRED": ("BioRED", 2022, 2022, 6, "Full", 0), "BioREDirect": ("BioREDirect", 2025, 2025, 6, "Full", 1),
    "EnzChemRED": ("EnzChemRED", 2024, 2024, 7, "Full", 1),
    "BioRelEx": ("BioRelEx", 2019, 2019, 8, "Full", 0), "ClinTE": ("Clin. TempEval", 2016, 2016.5, 9, "Full", 0), "WNUT": ("WNUT-2020", 2020, 2020.3, 10, "Full", 0), "RadGraphXL": ("RadGraph-XL", 2024, 2024, 11, "Full", 1),
    "CliJapRel": ("Japanese CR", 2024, 2024, 12, "Full", 1),
    "BiodiViz": ("BiodiViz", 2024, 2024, 13, "0", 1), "FREDC": ("FREDC", 2025, 2025, 14, "Partial", 1),
    "SemEval18": ("SemEval-2018 T7", 2018, 2018.4, 16, "Full", 0),
    "SciERC": ("SciERC", 2018, 2018, 17, "Full", 0), "SciREX": ("SciREX", 2020, 2020.3, 17, "Partial", 0), "PolyNERE": ("PolyNERE", 2024, 2024.3, 18, "Full", 1),
    "SciER": ("SciER", 2024, 2024, 19, "Full", 1),
}
BIO_E = [("PubMed", "GENIA"), ("PubMed", "ADE"), ("PubMed", "CDR"), ("PubMed", "ChemProt"),
         ("PubMed", "Nary"), ("PubMed", "GDA"), ("PubMed", "BioRED"), ("BioRED", "BioREDirect"),
         ("PubMed", "EnzChemRED"), ("PubMed", "BioRelEx"), ("SciERC", "SciREX")]
BIO_SECTIONS = [(0, "Biomedical"), (16, "Scientific")]


if __name__ == "__main__":
    main()
