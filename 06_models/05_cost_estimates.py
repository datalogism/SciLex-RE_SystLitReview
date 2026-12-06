"""Compute cost estimates for the model papers that document them (Section 6.7, Table tab:compute_cost).

    python 05_cost_estimates.py

Input: data/cost_inputs_v2.csv, one row per costed configuration (a model or model size, and a phase) with GPU-hours,
extracted on 2026-11-24 from the full text of the 100 papers whose cost report is coded (verbatim evidence for each
row in data/cost_extraction_quotes.json; all configurations, with or without GPU-hours, in data/cost_extraction.csv).
data/cost_inputs.csv (first-version hand extraction) is kept for the 6ND estimates of the first version (FLOPs (2)).

For every configuration with GPU-hours and a known device:
  (1) compute from time and hardware:  C = GPU-hours x 3600 x F_peak x U,  U in [0.3, 0.5]
      F_peak = peak dense mixed-precision (tensor-core) throughput of the device, vendor specifications;
      FP32 peak for devices without tensor cores (GTX 10xx, K40, TITAN Xp); FP16 for the P100.
      With alternative devices (e.g. "V100|A100"), the minimum uses the slowest one and the maximum the fastest.
  (3) energy:  E = GPU-hours x P_dev x PUE,  P_dev = board power (TDP), PUE = 1.5.
The configurations of a paper are then grouped by phase (one table row per paper and phase): GPU-hours, FLOPs and
energy are given as the range over its configurations.
Outputs: outputs/cost_estimates_rows.csv (per configuration), outputs/cost_estimates.csv (per paper and phase; the
row of the phase a paper is known for, pre-training when it documents one, carries the paper's label, the other
phases the label followed by the phase), outputs/tab_compute_cost.tex, outputs/cost_tags.json (COST_HARDWARE,
COST_GPU_HOURS, COST_PHASE, COST_PARAMS, COST_FLOPS, COST_ENERGY_KWH proposals for the SciLEx review).
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
# peak dense mixed-precision throughput (FLOP/s) and board power (kW)
DEV = {
    "V100": (125e12, 0.30), "A100": (312e12, 0.40), "H100": (989e12, 0.70), "RTX 2080 Ti": (53.8e12, 0.25),
    "RTX 3090": (71e12, 0.35), "RTX 4090": (165e12, 0.45), "RTX A6000": (154.8e12, 0.30), "T4": (65e12, 0.07),
    "GTX 1080": (8.9e12, 0.18), "GTX 1080 Ti": (11.3e12, 0.25), "A40": (149.7e12, 0.30),
    "K40": (4.29e12, 0.235), "P100": (18.7e12, 0.25), "Quadro RTX 8000": (130.5e12, 0.26), "TITAN Xp": (12.1e12, 0.25),
}
U_MIN, U_MAX, PUE = 0.3, 0.5, 1.5
PHASE = {"FT": r"\ft", "PT": r"\pt", "PT+FT": r"\ptft", "Inference": "inf."}
PHASE_WORD = {"FT": "fine-tuning", "PT": "pre-training", "PT+FT": "pre-training and fine-tuning", "Inference": "inference"}
PRIMARY = ["PT", "PT+FT", "FT", "Inference"]  # the phase a paper is known for, when it documents several
# papers whose own method is the prompted LLM: their fine-tuning rows are the baselines the authors trained
PRIMARY_OVERRIDE = {"Z887A96B": "Inference", "YLQ22L9F": "Inference"}  # QA4RE; Refiner (ATLOP, Eider, DREEAM baselines)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sci(x: float) -> str:
    e = int(math.floor(math.log10(x)))
    m = round(x / 10 ** e)
    if m >= 10:  # 9.6 rounds to 10: write 10^(e+1), not 10 x 10^e
        m, e = 1, e + 1
    return f"{m}{{\\times}}10^{{{e}}}" if m != 1 else f"10^{{{e}}}"


def rng(a: float, b: float) -> str:
    ea, eb = int(math.floor(math.log10(a))), int(math.floor(math.log10(b)))
    if ea == eb:
        lo, hi = round(a / 10 ** ea), round(b / 10 ** eb)
        return f"${lo}{{\\times}}10^{{{ea}}}$" if lo == hi else f"${lo}\\text{{--}}{hi}{{\\times}}10^{{{ea}}}$"
    return f"${sci(a)}\\text{{--}}{sci(b)}$"


def fmt_h(a, b) -> str:
    f = lambda v: f"{v:,.0f}" if v >= 10 else (f"{v:.1f}" if v >= 1 else (f"{v:.2f}" if v >= 0.01 else "<0.01"))
    return f(a) if f(a) == f(b) else f"{f(a)}--{f(b)}"


def fmt_p(a, b) -> str:
    f = lambda m: (f"{m / 1000:g}B" if m >= 1000 else f"{m:g}M") if m >= 1 else f"{m * 1000:g}K"
    if a is None:
        return "?"
    return f(a) if a == b else f"{f(a)}--{f(b)}"


def labels() -> dict[str, str]:
    """Short label of each paper: the first-version table label, else the short title, else the first author."""
    old = {r["key"]: r["label"] for r in csv.DictReader((HERE / "data" / "cost_inputs.csv").open(encoding="utf-8"))}
    csv.field_size_limit(10**9)
    out = {}
    for r in csv.DictReader((HERE / "data" / "papers.csv").open(encoding="utf-8")):
        short = (r.get("shortTitle") or "").strip()
        first = ((r.get("authors") or "").split(";")[0].split(",")[0].split() or [""])[-1]
        out[r["zotero_key"]] = old.get(r["zotero_key"]) or (short if short and len(short) <= 28 else (f"{first} et al." if first else r["title"][:28]))
    out.update(old)
    return out


def main() -> None:
    rows = list(csv.DictReader((HERE / "data" / "cost_inputs_v2.csv").open(encoding="utf-8")))
    v1 = {r["key"]: r for r in csv.DictReader((HERE / "data" / "cost_inputs.csv").open(encoding="utf-8"))}
    name = labels()
    per_row = []
    for r in rows:
        hmin, hmax = num(r["gpu_h_min"]), num(r["gpu_h_max"])
        devs = [d for d in r["device"].split("|") if d]
        e = dict(r)
        if hmin is not None and devs and all(d in DEV for d in devs):
            peaks, powers = [DEV[d][0] for d in devs], [DEV[d][1] for d in devs]
            e.update(flops_min=hmin * 3600 * min(peaks) * U_MIN, flops_max=hmax * 3600 * max(peaks) * U_MAX,
                     kwh_min=hmin * min(powers) * PUE, kwh_max=hmax * max(powers) * PUE)
        per_row.append(e)

    # one row per paper and phase
    groups = defaultdict(list)
    for e in per_row:
        groups[(e["key"], e["phase"])].append(e)
    phases_of = defaultdict(set)
    for k, ph in groups:
        phases_of[k].add(ph)
    out = []
    for (key, ph), es in groups.items():
        primary = PRIMARY_OVERRIDE.get(key) or min(phases_of[key], key=PRIMARY.index)
        g = {"key": key, "phase": ph, "year": es[0]["year"], "arch": es[0]["arch"], "cite": es[0]["cite"],
             "label": name.get(key, es[0]["label"]) + ("" if ph == primary else
                       " (baselines)" if key in PRIMARY_OVERRIDE else f" ({PHASE_WORD[ph]})"),
             "configurations": len(es)}
        hs = [(num(x["gpu_h_min"]), num(x["gpu_h_max"])) for x in es if num(x["gpu_h_min"]) is not None]
        g["gpu_h_min"], g["gpu_h_max"] = min(h[0] for h in hs), max(h[1] for h in hs)
        ps = [(num(x["params_m_min"]), num(x["params_m_max"])) for x in es if num(x["params_m_min"]) is not None]
        g["params_m_min"], g["params_m_max"] = (min(p[0] for p in ps), max(p[1] for p in ps)) if ps else (None, None)
        hw = []
        for x in es:
            if x["device"]:
                h = (f"{x['n_dev']}$\\times${x['device'].replace('|', '/')}" if x["n_dev"] else x["device"].replace("|", "/"))
                if h not in hw:
                    hw.append(h)
        g["device"] = "|".join(dict.fromkeys(d for x in es for d in x["device"].split("|") if d))
        g["hardware"] = ", ".join(hw)
        fl = [x for x in es if "flops_min" in x]
        if fl:
            g.update(flops_min=min(x["flops_min"] for x in fl), flops_max=max(x["flops_max"] for x in fl),
                     kwh_min=min(x["kwh_min"] for x in fl), kwh_max=max(x["kwh_max"] for x in fl),
                     flops_partial=len(fl) < len(es))
        g["energy_kwh_reported"] = next((x["energy_kwh_reported"] for x in es if x["energy_kwh_reported"]), "")
        g["status"] = "documented" if all(x["status"] == "documented" for x in es) else "partly documented"
        o = v1.get(key, {})
        g["flops_v1"] = o.get("flops_v1", "") if ph == o.get("phase") or ph == primary else ""
        g["gpu_h_v1"] = o.get("gpu_h_v1", "") if g["flops_v1"] else ""
        g["source"] = " / ".join(x["source"] for x in es)[:1500]
        out.append(g)

    def sort_value(e):
        if "flops_min" in e:
            return math.sqrt(e["flops_min"] * e["flops_max"]), False
        return math.sqrt(e["gpu_h_min"] * e["gpu_h_max"]) * 3600 * DEV["V100"][0] * 0.4, True

    # tags proposed to the review (one per paper: the primary phase)
    tags = {}
    for e in out:
        if e["label"] != name.get(e["key"]):
            continue
        t = []
        if e["hardware"]:
            t.append("COST_HARDWARE:" + e["hardware"].replace("$\\times$", "x").replace(" ", "").replace(",", "/"))
        t.append(f"COST_GPU_HOURS:{fmt_h(e['gpu_h_min'], e['gpu_h_max']).replace(',', '').replace('--', '-')}")
        t.append("COST_PHASE:" + {"FT": "FineTuning", "PT": "PreTraining", "PT+FT": "PreTraining+FineTuning", "Inference": "Inference"}[e["phase"]])
        if e["params_m_min"] is not None:
            t.append(f"COST_PARAMS:{fmt_p(e['params_m_min'], e['params_m_max']).replace('--', '-')}")
        if "flops_max" in e:
            t.append(f"COST_FLOPS:1e{int(round(math.log10(math.sqrt(e['flops_min'] * e['flops_max']))))}")
            t.append(f"COST_ENERGY_KWH:{fmt_h(e['kwh_min'], e['kwh_max']).replace(',', '').replace('--', '-')}")
        if e["energy_kwh_reported"]:
            t.append(f"COST_ENERGY_REPORTED:{e['energy_kwh_reported'].replace(' ', '')}")
        tags[e["key"]] = t
    (OUT / "cost_tags.json").write_text(json.dumps(tags, indent=1), encoding="utf-8")

    rcols = ["key", "label", "phase", "device", "n_dev", "gpu_h_min", "gpu_h_max", "params_m_min", "params_m_max",
             "flops_min", "flops_max", "kwh_min", "kwh_max", "status"]
    with (OUT / "cost_estimates_rows.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rcols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(per_row)
    cols = ["key", "label", "year", "phase", "configurations", "device", "hardware", "gpu_h_min", "gpu_h_max",
            "params_m_min", "params_m_max", "flops_min", "flops_max", "kwh_min", "kwh_max", "energy_kwh_reported",
            "flops_v1", "gpu_h_v1", "status", "source"]
    with (OUT / "cost_estimates.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(out, key=lambda e: (PRIMARY.index(e["phase"]), sort_value(e)[0])))

    # LaTeX table: grouped by phase, sorted within a phase by estimated compute (cheapest first)
    order = {"FT": 0, "PT": 1, "PT+FT": 2, "Inference": 3}
    phase_name = {"FT": "Fine-tuning", "PT": "Pre-training", "PT+FT": "Pre-training and fine-tuning",
                  "Inference": "Inference of prompted models"}
    lines = ["% Generated by supplementary_files/snapshot/05_cost_estimates.py -- do not edit by hand.",
             r"\begin{table*}[t!]", r"\centering",
             r"\caption{\upd{Training (or inference) cost of the model papers that document it, one row per paper "
             r"and phase, grouped by phase and sorted within each phase from the cheapest to the most costly by estimated compute "
             r"(centre of FLOPs (1); $^\ddagger$sorted on GPU-hours on an assumed V100 when the hardware is not known). Phase: \ft~fine-tuning, "
             r"\pt~pre-training, \ptft~both, inf.~inference of prompted models. GPU-hours: wall-clock hours multiplied by the number of "
             r"devices, or GPU-hours as reported; ranges cover the configurations (model sizes, datasets, settings) the paper reports. "
             r"FLOPs (1): GPU-hours $\times$ peak mixed-precision throughput of the device $\times$ a utilisation of 0.3--0.5. "
             r"FLOPs (2): $6ND$ estimate of the first version of this review. Energy: GPU-hours $\times$ device power $\times$ PUE 1.5. "
             r"Quantities extracted from the full text of the papers, with the quoted evidence in the supplementary file \texttt{cost\_extraction.csv}.}}",
             r"\label{tab:compute_cost}", r"\footnotesize", r"\resizebox{\textwidth}{!}{%",
             r"\begin{tabular}{clllllrrrr}", r"\toprule",
             r"Year & Model & Type & Phase & Params & Hardware & GPU-h & FLOPs (1) & FLOPs (2) & Energy (kWh) \\", r"\midrule"]
    current = None
    for e in sorted(out, key=lambda e: (order[e["phase"]], sort_value(e)[0])):
        if e["phase"] != current:
            if current is not None:
                lines.append(r"\midrule")
            current = e["phase"]
            lines.append(rf"\multicolumn{{10}}{{l}}{{\textit{{{phase_name[current]}}}}} \\")
        v, derived = sort_value(e)
        nm = e["label"].replace("&", r"\&").replace("_", r"\_") + (f"~\\cite{{{e['cite']}}}" if e["cite"] else "")
        if derived:
            nm += r"$^\ddagger$"
        f1 = rng(e["flops_min"], e["flops_max"]) if "flops_min" in e else f"$\\approx {sci(v)}$"
        f2 = f"${sci(num(e['flops_v1']))}$" if num(e["flops_v1"]) else "--"
        en = (fmt_h(e["kwh_min"], e["kwh_max"]) if "kwh_min" in e else
              (e["energy_kwh_reported"] + " (rep.)" if e["energy_kwh_reported"] else "--"))
        lines.append(" & ".join([e["year"], nm, e["arch"] or "--", PHASE[e["phase"]],
                                 fmt_p(e["params_m_min"], e["params_m_max"]), e["hardware"] or "--",
                                 fmt_h(e["gpu_h_min"], e["gpu_h_max"]), f1, f2, en]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}", r"\end{table*}", ""]
    (OUT / "tab_compute_cost.tex").write_text("\n".join(lines), encoding="utf-8")

    papers = {e["key"] for e in out}
    with_fl = {e["key"] for e in out if "flops_min" in e}
    allf = [x for e in out if "flops_min" in e for x in (e["flops_min"], e["flops_max"])]
    summary = {"configurations": len(per_row), "papers": len(papers), "rows": len(out),
               "papers_with_flops": len(with_fl), "rows_by_phase": {p: sum(e["phase"] == p for e in out) for p in order},
               "flops_range": [min(allf), max(allf)] if allf else None,
               "gpu_h_range": [min(e["gpu_h_min"] for e in out), max(e["gpu_h_max"] for e in out)]}
    (OUT / "cost_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for e in sorted(out, key=lambda e: (order[e["phase"]], sort_value(e)[0])):
        print(f"{e['phase']:9s} {e['label'][:34]:34s} {fmt_h(e['gpu_h_min'], e['gpu_h_max']):>14s}  "
              f"{(f'{e['flops_min']:.0e}-{e['flops_max']:.0e}' if 'flops_min' in e else '-'):16s} {e['hardware'][:40]}")


if __name__ == "__main__":
    main()
