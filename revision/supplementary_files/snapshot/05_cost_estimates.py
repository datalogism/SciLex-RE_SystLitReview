"""Compute cost estimates for the model papers that document them (Section 6.7, Table tab:compute_cost).

    python 05_cost_estimates.py

Input: data/cost_inputs.csv, built by hand from the evidence quotes collected by 04_cost_evidence.py
(each row keeps its source quote). For every paper with GPU-hours and a known device:
  (1) compute from time and hardware:  C = GPU-hours x 3600 x F_peak x U,  U in [0.3, 0.5]
      F_peak = peak dense mixed-precision (tensor-core) throughput of the device, vendor specifications;
      FP32 peak for devices without tensor cores (GTX 10xx).
  (3) energy:  E = GPU-hours x P_dev x PUE,  P_dev = board power (TDP), PUE = 1.5.
  (2) 6ND: the first-version estimates are kept for comparison (CostAnalysis.csv), where available.
Outputs: outputs/cost_estimates.csv, outputs/tab_compute_cost.tex, outputs/cost_tags.json (the tags
written to the SciLEx review: COST_HARDWARE, COST_GPU_HOURS, COST_PHASE, COST_PARAMS, COST_FLOPS,
COST_ENERGY_KWH).
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
# peak dense mixed-precision throughput (FLOP/s) and board power (kW)
DEV = {
    "V100": (125e12, 0.30), "A100": (312e12, 0.40), "H100": (989e12, 0.70), "RTX 2080 Ti": (53.8e12, 0.25),
    "RTX 3090": (71e12, 0.35), "RTX 4090": (165e12, 0.45), "RTX A6000": (154.8e12, 0.30), "T4": (65e12, 0.07),
    "GTX 1080": (8.9e12, 0.18), "GTX 1080 Ti": (11.3e12, 0.25), "A40": (149.7e12, 0.30),
}
U_MIN, U_MAX, PUE = 0.3, 0.5, 1.5
PHASE = {"FT": r"\ft", "PT": r"\pt", "PT+FT": r"\ptft", "Inference": "inf."}


def num(x: str):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sci(x: float) -> str:
    e = int(math.floor(math.log10(x)))
    m = x / 10 ** e
    return f"{m:.0f}{{\\times}}10^{{{e}}}" if round(m) != 1 else f"10^{{{e}}}"


def rng(a: float, b: float) -> str:
    ea, eb = int(math.floor(math.log10(a))), int(math.floor(math.log10(b)))
    if ea == eb:
        return f"${a / 10 ** ea:.0f}\\text{{--}}{b / 10 ** eb:.0f}{{\\times}}10^{{{ea}}}$"
    return f"${sci(a)}\\text{{--}}{sci(b)}$"


def fmt_h(a, b) -> str:
    f = lambda v: f"{v:,.0f}" if v >= 10 else (f"{v:.1f}" if v >= 1 else f"{v:.2f}")
    return f(a) if a == b else f"{f(a)}--{f(b)}"


def fmt_p(a, b) -> str:
    f = lambda m: (f"{m / 1000:g}B" if m >= 1000 else f"{m:g}M") if m >= 1 else f"{m * 1000:g}K"
    if a is None:
        return "?"
    return f(a) if a == b else f"{f(a)}--{f(b)}"


def main() -> None:
    rows = list(csv.DictReader((HERE / "data" / "cost_inputs.csv").open(encoding="utf-8")))
    out, tags = [], {}
    for r in rows:
        hmin, hmax = num(r["gpu_h_min"]), num(r["gpu_h_max"])
        devs = [d for d in r["device"].split("|") if d]
        known = devs and all(d in DEV for d in devs)
        e = dict(r)
        if hmin and known:
            fmin, fmax = DEV[devs[0]][0], DEV[devs[-1]][0]
            pmin, pmax = DEV[devs[0]][1], DEV[devs[-1]][1]
            e["flops_min"] = hmin * 3600 * fmin * U_MIN
            e["flops_max"] = hmax * 3600 * fmax * U_MAX
            e["kwh_min"] = hmin * pmin * PUE
            e["kwh_max"] = hmax * pmax * PUE
        out.append(e)
        t = []
        if r["device"]:
            t.append(f"COST_HARDWARE:{r['n_dev'] or '?'}x{r['device'].replace(' ', '').replace('|', '/')}")
        if hmin:
            t.append(f"COST_GPU_HOURS:{fmt_h(hmin, hmax).replace(',', '')}")
        t.append(f"COST_PHASE:{ {'FT': 'FineTuning', 'PT': 'PreTraining', 'PT+FT': 'PreTraining+FineTuning', 'Inference': 'Inference'}[r['phase']] }")
        if r["params_m_min"]:
            t.append(f"COST_PARAMS:{fmt_p(num(r['params_m_min']), num(r['params_m_max']))}")
        if "flops_max" in e:
            mid = math.sqrt(e["flops_min"] * e["flops_max"])
            t.append(f"COST_FLOPS:1e{int(round(math.log10(mid)))}")
            t.append(f"COST_ENERGY_KWH:{fmt_h(e['kwh_min'], e['kwh_max']).replace(',', '')}")
        elif r["energy_kwh_reported"]:
            t.append(f"COST_ENERGY_REPORTED:{r['energy_kwh_reported'].replace(' ', '')}")
        if r["status"].startswith("first version"):
            t = [x for x in t if not x.startswith(("COST_GPU_HOURS", "COST_PARAMS"))]  # not re-checked: no tag
        tags[r["key"]] = t
    cols = ["key", "label", "year", "phase", "device", "n_dev", "gpu_h_min", "gpu_h_max", "flops_min", "flops_max",
            "kwh_min", "kwh_max", "flops_v1", "gpu_h_v1", "status", "source"]
    with (OUT / "cost_estimates.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    tags = {k_: [t.replace("--", "-") for t in v] for k_, v in tags.items()}
    (OUT / "cost_tags.json").write_text(json.dumps(tags, indent=1), encoding="utf-8")

    # LaTeX table, sorted by GPU-hours
    key = lambda e: num(e["gpu_h_max"]) or 0
    lines = ["% Generated by supplementary_files/snapshot/05_cost_estimates.py -- do not edit by hand.",
             r"\begin{table*}[t!]", r"\centering",
             r"\caption{\textcolor{green!50!black}{Training (or inference) cost of the model papers that document it, sorted by "
             r"GPU-hours. Phase: \ft~fine-tuning, \pt~pre-training, \ptft~both, inf.~inference of prompted models. "
             r"GPU-hours as reported (ranges: several models or settings; wall-clock hours multiplied by the number of devices). "
             r"FLOPs (1): GPU-hours $\times$ peak mixed-precision throughput of the device $\times$ a utilisation of 0.3--0.5. "
             r"FLOPs (2): $6ND$ estimate of the first version of this review. Energy: GPU-hours $\times$ device power $\times$ PUE 1.5. "
             r"$^\dagger$Not re-checked: the V7 code of the paper records no cost information.}}",
             r"\label{tab:compute_cost}", r"\footnotesize", r"\resizebox{\textwidth}{!}{%",
             r"\begin{tabular}{clllllrrrr}", r"\toprule",
             r"Year & Model & Type & Phase & Params & Hardware & GPU-h & FLOPs (1) & FLOPs (2) & Energy (kWh) \\", r"\midrule"]
    for e in sorted(out, key=key):
        hmin, hmax = num(e["gpu_h_min"]), num(e["gpu_h_max"])
        name = e["label"] + (f"~\\cite{{{e['cite']}}}" if e["cite"] else "")
        if "(to check)" in e["status"]:
            name += r"$^\dagger$"
        hw = f"{e['n_dev']}$\\times${e['device'].replace('|', '/')}" if e["device"] and e["n_dev"] else (e["device"] or "--")
        f1 = rng(e["flops_min"], e["flops_max"]) if "flops_min" in e else "--"
        f2 = f"${sci(num(e['flops_v1']))}$" if num(e["flops_v1"]) else "--"
        en = (fmt_h(e["kwh_min"], e["kwh_max"]) if "kwh_min" in e else
              (e["energy_kwh_reported"] + " (rep.)" if e["energy_kwh_reported"] else "--"))
        lines.append(" & ".join([e["year"], name, e["arch"], PHASE[e["phase"]],
                                 fmt_p(num(e["params_m_min"]), num(e["params_m_max"])), hw,
                                 fmt_h(hmin, hmax) if hmin else "--", f1, f2, en]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}", r"\end{table*}", ""]
    (OUT / "tab_compute_cost.tex").write_text("\n".join(lines), encoding="utf-8")
    for e in sorted(out, key=key):
        print(f"{e['label'][:24]:24s} {e['gpu_h_min']:>7s}-{e['gpu_h_max']:<7s} "
              f"{(f'{e['flops_min']:.1e}-{e['flops_max']:.1e}' if 'flops_min' in e else '-'):24s} v1={e['flops_v1']:6s} "
              f"{(f'{e['kwh_min']:.0f}-{e['kwh_max']:.0f} kWh' if 'kwh_min' in e else '')}")


if __name__ == "__main__":
    main()
