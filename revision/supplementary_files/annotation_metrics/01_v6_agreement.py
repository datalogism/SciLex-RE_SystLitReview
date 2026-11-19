"""Cross-annotation study of the first version (V6 grid): summary of the per-dimension
Krippendorff alpha (MASI) of the three annotators per paper, by sub-corpus.

Input: data/v6_agreement.csv (doc_type, dim, alpha), computed in the first version from the
blind Zotero copies of the five annotators. Interpretation thresholds: Krippendorff (2004).

Outputs: v6_agreement_summary.csv, tab_v6_agreement.tex
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median

from agreement import interpret
from common import fmt, read_csv, write_csv, write_tex_table

ORDER = ["good", "tentative", "moderate", "fair", "poor"]


def main() -> None:
    rows = read_csv("v6_agreement.csv")
    by = defaultdict(list)
    for r in rows:
        by[r["doc_type"].replace("_subset", "")].append((r["dim"], float(r["alpha"])))
    out, tex = [], []
    for sub in ("surveys", "datasets", "models"):
        vals = by[sub]
        alphas = [a for _, a in vals]
        cls = Counter(interpret(a) for a in alphas)
        out.append({"subset": sub, "dimensions": len(vals), "median_alpha": round(median(alphas), 3),
                    **{c: cls[c] for c in ORDER},
                    "lowest": "; ".join(f"{d} ({a:.2f})" for d, a in sorted(vals, key=lambda x: x[1])[:4])})
        tex.append([sub.capitalize(), len(vals), fmt(median(alphas))] + [cls[c] for c in ORDER])
    write_csv("v6_agreement_summary.csv", out)
    write_tex_table("tab_v6_agreement.tex",
                    ["Sub-corpus", "Dimensions", r"Median $\alpha$", r"$\geq$.80", ".67--.80", ".40--.67",
                     ".20--.40", "$<$.20"],
                    tex,
                    r"Cross-annotation study of the first version (V6 grid, three annotators per paper): "
                    r"number of dimensions per agreement level (Krippendorff's $\alpha$, MASI).",
                    "tab:v6_agreement")
    for r in out:
        print(r)


if __name__ == "__main__":
    main()
