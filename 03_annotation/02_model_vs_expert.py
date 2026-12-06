"""Agreement between annotation models and the domain expert (gold v1, human codes).

For each model: exact match, precision, recall, F1 and Krippendorff's alpha (MASI),
overall and per paper type, with 95% bootstrap CIs (papers resampled). Per dimension:
alpha of each main model against the expert, and alpha among the models themselves
(a dimension on which the models also disagree with each other is likely ill-defined,
not just hard for one model).

Cells whose human code started from an LLM proposal (decided before the gold export)
are removed, so that no model is scored against its own answers.

Outputs (./outputs): model_vs_expert.csv, model_vs_expert_by_dim.csv,
                     tab_model_vs_expert.tex, tab_alpha_by_dim.tex
"""

from __future__ import annotations

import math
from collections import defaultdict

from agreement import alpha, alpha_parts, bootstrap, interpret, pooled_alpha, set_scores
from common import (GOLD_V1_EXPORTED_AT, fmt, gold_paper_ids, gold_v1, label, model_answers,
                    proposal_cells_before, tex_escape, write_csv, write_tex_table)

MIN_CELLS_MAIN = 300   # models with at least this many scored cells get per-dimension columns
MIN_UNITS_DIM = 10     # dimensions with fewer scored cells are not reported per dimension


def pooled(cells: list[tuple]) -> float:
    """cells: (paper, tag, gold, pred) -> alpha pooled within dimensions."""
    by_dim = defaultdict(list)
    for _, tag, g, p in cells:
        by_dim[tag].append([g, p])
    return pooled_alpha(by_dim)


def summary(cells: list[tuple]) -> dict:
    n = len(cells)
    if not n:
        return {}
    e = p = r = 0.0
    for _, _, g, pred in cells:
        ex, pr, rc = set_scores(g, pred)
        e, p, r = e + ex, p + pr, r + rc
    p, r = p / n, r / n
    by_paper = defaultdict(list)
    for c in cells:
        by_paper[c[0]].append(c)
    a = pooled(cells)
    lo, hi = bootstrap(by_paper, pooled)
    return {"papers": len(by_paper), "cells": n, "exact": e / n, "precision": p, "recall": r,
            "f1": 2 * p * r / (p + r) if p + r else 0.0, "alpha": a, "alpha_lo": lo, "alpha_hi": hi}


def main() -> None:
    gold = gold_v1()
    ids = gold_paper_ids()
    biased = proposal_cells_before(GOLD_V1_EXPORTED_AT)
    removed = {(k, t) for (k, t) in gold if any((i, t) in biased for i in ids.get(k, ()))}
    gold = {c: v for c, v in gold.items() if c not in removed}
    answers = model_answers()
    print(f"gold v1: {len(gold)} human-only cells ({len(removed)} proposal-derived cells removed)")

    rows, tex_rows, main_models = [], [], []
    scored: dict[str, list] = {}
    for model, ans in sorted(answers.items(), key=lambda kv: -len(kv[1])):
        tags = {t for (_, t) in ans}
        papers = {k for (k, _) in ans}
        eligible = [(k, t) for (k, t) in gold if k in papers and t in tags]
        cells = [(k, t, gold[(k, t)][1], ans[(k, t)]) for (k, t) in eligible if (k, t) in ans]
        if not cells:
            continue
        scored[model] = cells
        coverage = len(cells) / len(eligible)
        for ptype in ("all", "surveys", "datasets", "models", "benchmarks"):
            sub = cells if ptype == "all" else [c for c in cells if gold[(c[0], c[1])][0] == ptype]
            s = summary(sub)
            if not s:
                continue
            rows.append({"model": label(model), "model_id": model, "paper_type": ptype,
                         "coverage": round(coverage, 3), **{k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}})
            if ptype == "all" and s["cells"] >= 100:
                tex_rows.append([tex_escape(label(model)), s["papers"], s["cells"], fmt(s["exact"]), fmt(s["f1"]),
                                 f"{fmt(s['alpha'])} [{fmt(s['alpha_lo'])}, {fmt(s['alpha_hi'])}]"])
        if len(cells) >= MIN_CELLS_MAIN:
            main_models.append(model)
        print(f"{label(model):40} cells={len(cells):5}")

    write_csv("model_vs_expert.csv", rows)
    write_tex_table("tab_model_vs_expert.tex",
                    ["Model", "Papers", "Cells", "Exact", "F1", r"$\alpha$ [95\% CI]"], tex_rows,
                    r"Agreement of annotation models with the domain expert on the human codes of the "
                    r"V7 grid (gold v1, cells without any LLM proposal). Exact: the model's value set "
                    r"equals the expert's. $\alpha$: Krippendorff's alpha with MASI distance, pooled "
                    r"within dimensions; CI by bootstrap over papers.",
                    "tab:model_vs_expert")

    # per dimension: each main model vs expert, and agreement among the main models
    dims = sorted({t for (_, t) in gold})
    dim_rows, dim_tex = [], []
    for tag in dims:
        row = {"dimension": tag}
        n_ok = False
        for m in main_models:
            units = [[g, p] for (k, t, g, p) in scored[m] if t == tag]
            row[f"alpha_{label(m)}"] = round(alpha(units), 3) if len(units) >= MIN_UNITS_DIM else ""
            row[f"n_{label(m)}"] = len(units)
            n_ok |= len(units) >= MIN_UNITS_DIM
        # among models (and with the expert) on the cells every main model answered
        common = None
        for m in main_models:
            keys = {(k, t) for (k, t, _, _) in scored[m] if t == tag}
            common = keys if common is None else common & keys
        common = sorted(common or [])
        preds = {m: {(k, t): p for (k, t, _, p) in scored[m]} for m in main_models}
        units_models = [[preds[m][c] for m in main_models] for c in common]
        units_all = [[gold[c][1]] + u for c, u in zip(common, units_models)]
        row["n_common"] = len(common)
        row["alpha_among_models"] = round(alpha(units_models), 3) if len(common) >= MIN_UNITS_DIM else ""
        row["alpha_models_and_expert"] = round(alpha(units_all), 3) if len(common) >= MIN_UNITS_DIM else ""
        if n_ok:
            dim_rows.append(row)
            cells = [r"\texttt{" + tex_escape(tag) + "}"]
            for m in main_models:
                v = row[f"alpha_{label(m)}"]
                cells.append(fmt(v) if v != "" else "--")
            cells.append(fmt(row["alpha_among_models"]) if row["alpha_among_models"] != "" else "--")
            cells.append(str(len(common)))
            dim_tex.append(cells)
    write_csv("model_vs_expert_by_dim.csv", dim_rows)
    # per contribution type and dimension (for the figures)
    by_type = []
    for m in main_models:
        groups = defaultdict(list)
        for (k, t, g, p) in scored[m]:
            groups[(gold[(k, t)][0], t)].append([g, p])
        for (ptype, tag), units in sorted(groups.items()):
            by_type.append({"model": label(m), "paper_type": ptype, "dimension": tag, "cells": len(units),
                            "alpha": round(alpha(units), 3)})
    write_csv("model_vs_expert_by_dim_type.csv", by_type)
    write_tex_table("tab_alpha_by_dim.tex",
                    ["Dimension"] + [tex_escape(label(m)) for m in main_models] + ["Among models", "Cells"],
                    dim_tex,
                    r"Krippendorff's $\alpha$ (MASI) per V7 dimension: each model against the expert, "
                    r"and among the models on the cells they all answered (dimensions with at least "
                    + str(MIN_UNITS_DIM) + r" scored cells).",
                    "tab:alpha_by_dim", size=r"\scriptsize")
    print("wrote outputs/model_vs_expert*.csv, tab_model_vs_expert.tex, tab_alpha_by_dim.tex")


if __name__ == "__main__":
    main()
