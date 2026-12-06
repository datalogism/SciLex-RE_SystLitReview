"""From V6 disagreement to V7: did the revised dimensions become easier to code consistently?

For each V6 dimension of the cross-annotation study, lists the V7 dimension(s) that replace
it (grid column 'Replaces (V6)'), the V6 inter-annotator alpha, and for the V7 dimension(s)
the alpha of the best model against the expert (02) and the expert's correction rate on the
proposals (03). Run 02 and 03 first.

Output: v6_to_v7.csv, tab_v6_to_v7.tex
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict

from common import OUT, fmt, grid, read_csv, tex_escape, write_csv, write_tex_table

MODEL_COLUMN = "alpha_DeepSeek V4.1 Flash"


def key(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def main() -> None:
    v6 = defaultdict(dict)
    for r in read_csv("v6_agreement.csv"):
        v6[r["dim"]][r["doc_type"].replace("_subset", "")] = float(r["alpha"])
    replaced_by = defaultdict(list)
    for tag, row in grid().items():
        for part in re.split(r"[;+]", row.get("Replaces (V6)", "")):
            m = re.match(r"\s*([A-Z][A-Z_]+)", part)
            if m:
                replaced_by[key(m.group(1))].append(tag)
    with (OUT / "model_vs_expert_by_dim.csv").open(encoding="utf-8") as f:
        model_alpha = {r["dimension"]: r.get(MODEL_COLUMN, "") for r in csv.DictReader(f)}
    with (OUT / "proposals_by_dim.csv").open(encoding="utf-8") as f:
        corrected = {r["dimension"]: (float(r["correct_rate"]), int(r["decisions"])) for r in csv.DictReader(f)}

    rows, tex = [], []
    for dim, subsets in sorted(v6.items(), key=lambda kv: min(kv[1].values())):
        v7 = sorted(set(replaced_by.get(key(dim), [])))
        a_v6 = min(subsets.values())
        a_v7 = [float(model_alpha[t]) for t in v7 if model_alpha.get(t) not in (None, "")]
        corr = [corrected[t] for t in v7 if t in corrected]
        corr_rate = sum(c * n for c, n in corr) / sum(n for _, n in corr) if corr else float("nan")
        rows.append({"v6_dimension": dim, "v6_alpha_min": round(a_v6, 3),
                     "v6_alpha_by_subset": "; ".join(f"{k}={v:.2f}" for k, v in sorted(subsets.items())),
                     "v7_dimensions": " | ".join(v7) or "(dropped)",
                     "v7_model_vs_expert_alpha": "; ".join(f"{a:.2f}" for a in a_v7),
                     "v7_correction_rate": round(corr_rate, 3) if corr else ""})
        tex.append([r"\texttt{" + tex_escape(dim) + "}", fmt(a_v6),
                    ", ".join(r"\texttt{" + tex_escape(t) + "}" for t in v7) or "--",
                    ", ".join(fmt(a) for a in a_v7) or "--",
                    f"{100 * corr_rate:.0f}\\%" if corr else "--"])
    write_csv("v6_to_v7.csv", rows)
    write_tex_table("tab_v6_to_v7.tex",
                    [r"V6 dimension", r"V6 $\alpha$ (min)", "V7 dimension(s)", r"V7 $\alpha$ model--expert",
                     "V7 corrected"],
                    tex,
                    r"From V6 to V7. V6 $\alpha$: lowest inter-annotator agreement over the sub-corpora "
                    r"in the cross-annotation study. V7 $\alpha$: DeepSeek V4.1 Flash against the expert "
                    r"(Table~\ref{tab:alpha_by_dim}). V7 corrected: share of proposals the expert corrected.",
                    "tab:v6_to_v7", align="llp{5cm}ll", size=r"\scriptsize")
    print(f"{len(rows)} V6 dimensions linked; {sum(1 for r in rows if r['v7_dimensions'] == '(dropped)')} without V7 successor")


if __name__ == "__main__":
    main()
