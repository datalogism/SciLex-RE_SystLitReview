"""Saturation of the RE benchmarks, per evaluation configuration (Section 7.3).

    python -I 02_saturation.py      # after 01_clean_benchmarks.py; standard library only

Compression index of Akhtar et al. (2026, "When AI Benchmarks Plateau"), computed on the k best
scores of a configuration, complemented with a label ceiling (Brenndoerfer 2026): with an estimated
share eps of wrong test labels, a perfect system cannot exceed C = 1 - eps.

    SE(s) = sqrt(s (1 - s) / n^alpha)            n: gold evaluation units of the test set
    R     = (s_1 - s_k) / sqrt(SE(s_1)^2 + SE(s_k)^2)
    S     = exp(-R^2)                            in [0, 1]; high = top models indistinguishable

Status of a configuration (m: number of models with a score):
    insufficient    m < 4
    discriminative  S < 0.3
    watch           0.3 <= S < 0.7
    saturated       S >= 0.7 and C - s_1 <= 2 SE(s_1)
    stagnant        S >= 0.7 and the best score is far from the ceiling

Main setting alpha = 0.5, k = min(5, m), all non-dropped scores. Robustness: k = 3, alpha = 1, and
without the scores whose source could not be verified. Plateau year: first year from which the best
score so far stays within 2 sqrt(2) SE(s_1) of the final best score, with alpha = 1 (sampling error of
the test set; alpha = 0.5 would make every benchmark look flat).

Outputs: outputs/saturation.csv, outputs/saturation.json, outputs/tab_saturation.tex
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
ALPHA, K, M_MIN = 0.5, 5, 4

# Estimated share of wrong test labels (label ceiling C = 1 - eps). None: no estimate (C = 1, flagged).
CEILING = {}  # no reliable estimate yet (see README): C = 1 everywhere, reported as such
DISPLAY = {"NYT24-exact": "NYT (Zeng et al.), exact", "NYT24-partial": "NYT$^*$ (Zeng et al.), partial",
           "NYT29": "NYT10-HRL (NYT29)", "NYT11-HRL": "NYT11-HRL", "WebNLG-exact": "WebNLG, exact",
           "WebNLG-partial": "WebNLG$^*$, partial", "TACRED": "TACRED", "Re-TACRED": "Re-TACRED",
           "SemEval2010T8": "SemEval-2010 Task 8", "DocRED": "DocRED, human-annotated training",
           "DocRED-DS": "DocRED, with distant data", "DocRED-e2e": "DocRED, end-to-end", "Re-DocRED": "Re-DocRED",
           "FewRel-5w1s": "FewRel 5-way 1-shot", "FewRel-5w5s": "FewRel 5-way 5-shot", "FewRel-10w1s": "FewRel 10-way 1-shot",
           "FewRel-10w5s": "FewRel 10-way 5-shot", "ACE2005": "ACE05 (end-to-end)", "SciERC": "SciERC (end-to-end)",
           "CoNLL04": "CoNLL04 (end-to-end)", "ADE": "ADE (end-to-end, 10-fold)", "CDR": "CDR", "GDA": "GDA",
           "ChemProt": "ChemProt", "DDI": "DDI 2013", "TACREV": "TACREV", "BioRED": "BioRED", "DialogRE": "DialogRE"}
# configurations left out of the table built from the records: matching criterion not stated, duplicate metric
TABLE_SKIP = {"NYT24-unspecified", "WebNLG-unspecified", "DocRED-IgnF1", "NYT10-Riedel-AUC"}


def se(s: float, n: float, alpha: float) -> float:
    return math.sqrt(s * (1 - s) / n ** alpha)


def index(scores: list[float], n: float, alpha: float = ALPHA, k: int = K) -> dict:
    top = sorted(scores, reverse=True)[:k]
    s1, sk = top[0], top[-1]
    se_d = math.sqrt(se(s1, n, alpha) ** 2 + se(sk, n, alpha) ** 2)
    r = (s1 - sk) / se_d
    return {"k": len(top), "s1": s1, "sk": sk, "R": r, "S": math.exp(-r * r), "se1": se(s1, n, alpha), "se_d": se_d}


def status(S: float, s1: float, se1: float, ceiling: float) -> str:
    if S < 0.3:
        return "discriminative"
    if S < 0.7:
        return "watch"
    return "saturated" if ceiling - s1 <= 2 * se1 else "stagnant"


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["clean", "records"], default="clean",
                    help="clean: consolidated file (01); records: results extracted from the papers (04)")
    a = ap.parse_args()
    suffix = "" if a.source == "clean" else "_records"
    cfile, dfile = (("configurations.csv", "benchmark_clean.csv") if a.source == "clean"
                    else ("configurations_records.csv", "benchmark_records.csv"))
    configs = {r["config"]: r for r in csv.DictReader((OUT / cfile).open(encoding="utf-8"))}
    rows = defaultdict(list)
    for r in csv.DictReader((OUT / dfile).open(encoding="utf-8")):
        if r["config"] in configs and r["status"] != "dropped" and "dropped" not in r["status"]:
            rows[r["config"]].append({**r, "s": float(r["score"]) / 100, "year": int(r["year"]),
                                      "unver": "unverified" in r["status"]})
    results = []
    for name, c in configs.items():
        # clean: all scores, alternative = verified only; records: own-paper, verified or corroborated scores,
        # alternative = all extracted scores (including baselines read in a single table)
        alt_rows = [r for r in rows[name] if not r["unver"]] if a.source == "clean" else rows[name]
        rs = rows[name] if a.source == "clean" else [r for r in rows[name] if not r["unver"]]
        n = float(c["n_test"]) if c["n_test"] else None
        res = {"config": name, "dataset": c["dataset"], "version": c["version"], "setting": c["setting"],
               "metric": c["metric"], "matching": c["matching"], "n": n, "m": len(rs),
               "m_unverified": sum(r["unver"] for r in rs), "m_alt": len(alt_rows)}
        if len(rs) < M_MIN or n is None:
            res["status"] = "insufficient" if len(rs) < M_MIN else "no test size"
            results.append(res)
            continue
        eps = CEILING.get(name, {}).get("eps")
        ceiling = 1 - eps if eps is not None else 1.0
        scores = [r["s"] for r in rs]
        main_ = index(scores, n, k=min(K, len(rs)))
        res.update({"s1": main_["s1"], "sk": main_["sk"], "k": main_["k"], "S": main_["S"], "ceiling": ceiling,
                    "ceiling_estimated": eps is not None, "headroom": ceiling - main_["s1"], "two_se1": 2 * main_["se1"],
                    "status": status(main_["S"], main_["s1"], main_["se1"], ceiling),
                    "best": max(rs, key=lambda r: r["s"])["model"]})
        variants = {"k3": dict(k=min(3, len(rs))), "alpha1": dict(alpha=1.0, k=min(K, len(rs)))}
        for v, kw in variants.items():
            x = index(scores, n, **kw)
            res[f"S_{v}"] = x["S"]
            res[f"status_{v}"] = status(x["S"], x["s1"], x["se1"], ceiling)
        ver = [r["s"] for r in alt_rows]
        if len(ver) >= M_MIN and len(ver) != len(rs):
            x = index(ver, n, k=min(K, len(ver)))
            res["S_verified"], res["status_verified"] = x["S"], status(x["S"], x["s1"], x["se1"], ceiling)
        # plateau year: from then on the best score so far is within 2 SE_delta of the final best
        best_by_year, best = {}, 0.0
        for y in sorted({r["year"] for r in rs}):
            best = max(best, max(r["s"] for r in rs if r["year"] == y))
            best_by_year[y] = best
        # plateau: sampling error of the test set itself (alpha = 1), not the conservative alpha = 0.5
        tol = 2 * math.sqrt(2) * se(main_["s1"], n, 1.0)
        res["plateau_year"] = min(y for y, b in best_by_year.items() if main_["s1"] - b <= tol)
        res["best_by_year"] = best_by_year
        results.append(res)

    cols = ["config", "dataset", "version", "setting", "metric", "matching", "n", "m", "m_unverified", "m_alt", "k", "best", "s1", "sk",
            "S", "S_k3", "S_alpha1", "S_verified", "ceiling", "ceiling_estimated", "headroom", "two_se1", "plateau_year",
            "status", "status_k3", "status_alpha1", "status_verified"]
    with (OUT / f"saturation{suffix}.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        for r in results:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    (OUT / f"saturation{suffix}.json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")

    def f2(x):
        return "--" if x is None else f"{x:.2f}"

    L = ["% Generated by supplementary_files/benchmark_saturation/02_saturation.py -- do not edit by hand.",
         r"\begin{tabular}{@{}lrrcccccl@{}}", r"\toprule",
         r"Configuration & $n$ & $m$ & $s_1$ / $s_k$ & $S$ & $S_{k=3}$ & $S_{\alpha=1}$ & Plateau & Status \\", r"\midrule"]
    for r in results:
        if a.source == "records" and (r["config"] in TABLE_SKIP or r["m"] < M_MIN or "S" not in r):
            continue
        label = DISPLAY.get(r["config"], r["config"])
        if "S" not in r:
            L.append(rf"{label} & {f'{int(r['n']):,}' if r['n'] else '--'} & {r['m']} & & & & & & {r['status']} \\")
            continue
        flag = r"$^\dagger$" if r["m_unverified"] else ""
        L.append(rf"{label}{flag} & {int(r['n']):,} & {r['m']} & {r['s1']:.3f} / {r['sk']:.3f} & "
                 rf"{f2(r['S'])} & {f2(r['S_k3'])} & {f2(r['S_alpha1'])} & {r['plateau_year']} & {r['status']} \\")
    L += [r"\bottomrule", r"\end{tabular}", ""]
    (OUT / f"tab_saturation{suffix}.tex").write_text("\n".join(L), encoding="utf-8")

    print(f"{'configuration':16}{'m':>3}{'n':>7}  s1/sk        S    k=3  a=1  verif  plateau  status (k3, a1, verified)")
    for r in results:
        if "S" not in r:
            print(f"{r['config']:16}{r['m']:>3}  {r['status']}")
            continue
        print(f"{r['config']:16}{r['m']:>3}{int(r['n']):>7}  {r['s1']:.3f}/{r['sk']:.3f}  {r['S']:.2f}  {r['S_k3']:.2f} "
              f"{r['S_alpha1']:.2f}  {f2(r.get('S_verified'))}   {r['plateau_year']}    {r['status']} "
              f"({r['status_k3']}, {r['status_alpha1']}, {r.get('status_verified', '=')})")


if __name__ == "__main__":
    main()
