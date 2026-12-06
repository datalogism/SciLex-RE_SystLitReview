"""Cost of the LLM API calls made by the model papers (Section 6.7).

    python 06_api_costs.py

Inputs:
  data/llm_api_usage.json  per paper, every use of a hosted LLM API extracted from the full text (model id, purpose,
                           number of calls, tokens per call, reported cost or tokens, with verbatim quotes)
  data/llm_api_prices.csv  list prices (USD per 1M input / output / training tokens) of each API model when it was used
Method: the cost reported by the paper when it gives one; otherwise
  cost = n_calls x (tokens_in x price_in + tokens_out x price_out) / 1e6     (min and max over the token ranges)
  (reported total tokens are priced directly; fine-tuning training tokens at the training price).
Quality: stated (cost or tokens given by the paper), derived (calls and lengths from numbers stated in the paper),
rough (key numbers assumed); uses with nothing to price are listed with an empty cost. Uses already covered by a
cost the paper reports for several uses (included_in_reported) are priced but left out of the paper's total.
Batch API calls are charged 50% of the list price.
Outputs: outputs/api_costs.csv (one row per use), outputs/api_costs_by_paper.csv (per-paper total).
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"


def load_prices():
    rows = list(csv.DictReader((HERE / "data" / "llm_api_prices.csv").open(encoding="utf-8")))
    return sorted(rows, key=lambda r: -len(r["model_pattern"]))  # most specific pattern first


def norm(s: str) -> str:
    return re.sub(r"[\s_]+", "-", (s or "").lower())


def price_for(model: str, purpose: str, period: str, prices):
    m = norm(model)
    if purpose == "fine-tuning" or "fine-tun" in m:
        for base in ("gpt-4o", "gpt-3.5-turbo"):
            if base in m:
                return next(p for p in prices if p["model_pattern"] == f"{base} fine-tuning")
    # unversioned gpt-3.5-turbo: pick the snapshot that was current when the calls were made
    if re.fullmatch(r"(gpt-3\.5-turbo|chatgpt|gpt-3\.5)", m) and period:
        y = re.search(r"(20\d\d)", period)
        if y and int(y.group(1)) >= 2024:
            m = "gpt-3.5-turbo-0125"
        elif y and int(y.group(1)) == 2023 and re.search(r"(jan|feb|mar|apr|may)", period.lower()):
            m = "gpt-3.5-turbo-0301"
    if m in ("chatgpt", "gpt-3.5"):
        m = "gpt-3.5-turbo"
    for p in prices:
        if norm(p["model_pattern"]) in m:
            return p
    return None


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main() -> None:
    prices = load_prices()
    usage = json.loads((HERE / "data" / "llm_api_usage.json").read_text(encoding="utf-8"))
    out = []
    for paper in usage:
        for u in paper["uses"]:
            models = [x.strip() for x in re.split(r"\||;|/| and ", u["model"]) if x.strip()]
            ps = [price_for(x, u["purpose"], u.get("usage_period") or paper.get("date", ""), prices) for x in models]
            ps = [p for p in ps if p]
            lo = hi = None
            basis = ""
            if u.get("reported_cost_usd") is not None:
                lo = hi = u["reported_cost_usd"]
                basis = "reported"
            elif ps and u.get("reported_tokens_in") is not None:
                tin, tout = u["reported_tokens_in"], u.get("reported_tokens_out") or 0
                key = "usd_per_m_train" if u["purpose"] == "fine-tuning" and ps[0]["usd_per_m_train"] else "usd_per_m_in"
                c = [(tin * fnum(p[key]) + tout * fnum(p["usd_per_m_out"])) / 1e6 for p in ps]
                lo, hi, basis = min(c), max(c), "reported tokens x list price"
            elif ps and u.get("n_calls") and u.get("tokens_in_max") is not None:
                n = u["n_calls"]
                tin = (u.get("tokens_in_min") or u["tokens_in_max"], u["tokens_in_max"])
                tout = (u.get("tokens_out_min") or 0, u.get("tokens_out_max") or 0)
                cl = [n * (tin[0] * fnum(p["usd_per_m_in"]) + tout[0] * fnum(p["usd_per_m_out"])) / 1e6 for p in ps]
                ch = [n * (tin[1] * fnum(p["usd_per_m_in"]) + tout[1] * fnum(p["usd_per_m_out"])) / 1e6 for p in ps]
                lo, hi, basis = min(cl), max(ch), "calls x tokens x list price"
            if u.get("batch_api") and lo is not None:
                lo, hi, basis = lo * 0.5, hi * 0.5, basis + " x 0.5 (Batch API)"
            out.append({
                "key": paper["key"], "label": u["label"], "purpose": u["purpose"], "model": u["model"],
                "priced_as": "|".join(p["model_pattern"] for p in ps), "n_calls": u.get("n_calls"),
                "tokens_in": f"{u.get('tokens_in_min')}-{u.get('tokens_in_max')}" if u.get("tokens_in_max") is not None else "",
                "tokens_out": f"{u.get('tokens_out_min')}-{u.get('tokens_out_max')}" if u.get("tokens_out_max") is not None else "",
                "cost_usd_min": None if lo is None else round(lo, 2), "cost_usd_max": None if hi is None else round(hi, 2),
                "basis": basis, "quality": u["estimate_quality"],
                "included_in_reported": u.get("included_in_reported", ""),
                "assumptions": "; ".join(x for x in (u.get("n_calls_basis"), u.get("tokens_basis"), u.get("reported_cost_scope")) if x),
            })
    cols = list(out[0])
    with (OUT / "api_costs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    per = defaultdict(lambda: [0.0, 0.0, set(), 0])
    for r in out:
        if r["included_in_reported"]:
            continue
        if r["cost_usd_min"] is None:
            per[r["key"]][3] += 1
            continue
        per[r["key"]][0] += r["cost_usd_min"]
        per[r["key"]][1] += r["cost_usd_max"]
        per[r["key"]][2].add(r["quality"])
    usage_by_key = {p["key"]: p for p in usage}
    with (OUT / "api_costs_by_paper.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["key", "title", "cost_usd_min", "cost_usd_max", "quality", "uses_priced", "uses_not_priced"])
        for k, (a, b, q, n) in sorted(per.items(), key=lambda x: -x[1][1]):
            m = sum(1 for r in out if r["key"] == k and r["cost_usd_min"] is not None and not r["included_in_reported"])
            w.writerow([k, usage_by_key[k]["title"], round(a, 2), round(b, 2), "/".join(sorted(q)), m, n])
    for k, (a, b, q, n) in sorted(per.items(), key=lambda x: -x[1][1]):
        print(f"{k}  ${a:,.2f} - ${b:,.2f}  {'/'.join(sorted(q)) or '-'}" + (f"  ({n} use(s) not priced)" if n else ""))
    write_table(per, out, usage_by_key)


def write_table(per, out, usage_by_key) -> None:
    """LaTeX table (appendix): API cost per paper, from the most to the least costly."""
    import re as _re
    csv.field_size_limit(10**9)
    papers = {r["zotero_key"]: r for r in csv.DictReader((HERE / "data" / "papers.csv").open(encoding="utf-8"))}
    bib = (HERE.parent / "00_corpus" / "article_references.bib").read_text(encoding="utf-8")
    cite = {}
    for e in _re.split(r"\n@", bib):
        k, d = _re.match(r"\w+\{([^,]+),", e), _re.search(r"doi\s*=\s*\{([^}]+)\}", e, _re.I)
        if k and d:
            cite.setdefault(d.group(1).strip().lower(), k.group(1).strip())
    rep = {r["key"] for r in out if r["basis"] == "reported" and not r["included_in_reported"]}
    lines = ["% Generated by supplementary_files/snapshot/06_api_costs.py -- do not edit by hand.",
             r"\begin{table}[t!]", r"\centering",
             r"\caption{\upd{Cost of the LLM API calls of the model papers that use a hosted LLM, from the most to the least costly. "
             r"Cost: reported by the paper ($^r$), or estimated as calls $\times$ tokens per call $\times$ the list price of the model "
             r"when it was used (calls and lengths stated or derived from the paper, $^d$; key numbers assumed, $^a$). Calls already "
             r"covered by a cost the paper reports are not added. Evidence and assumptions per call in the supplementary file "
             r"\texttt{api\_costs.csv}.}}",
             r"\label{tab:api_cost}", r"\footnotesize", r"\resizebox{\columnwidth}{!}{%", r"\begin{tabular}{lllr}", r"\toprule",
             r"Year & Paper & Models & Cost (USD) \\", r"\midrule"]
    for k, (a, b, q, n) in sorted(per.items(), key=lambda x: -x[1][1]):
        if b <= 0:
            continue
        p = papers.get(k, {})
        y = _re.search(r"(19|20)\d\d", p.get("date", "") or "")
        doi = (p.get("DOI") or "").lower().replace("https://doi.org/", "")
        lab = (p.get("shortTitle") or "").strip()
        if not lab or len(lab) > 22:
            first = ((p.get("authors") or "").split(";")[0].split(",")[0].split() or [""])[-1]
            lab = f"{first} et al." if first else usage_by_key[k]["title"][:22]
        lab = lab.replace("&", r"\&") + (f"~\\cite{{{cite[doi]}}}" if doi in cite else "")
        models = sorted({m.strip() for r in out if r["key"] == k and r["priced_as"] for m in r["priced_as"].split("|")})
        models = ", ".join(models[:3]) + (", \\ldots" if len(models) > 3 else "")
        mark = "^r" if k in rep and q == {"stated"} else ("^d" if "rough" not in q else "^a")
        cost = f"{a:,.0f}" if round(a) == round(b) else f"{a:,.0f}--{b:,.0f}"
        lines.append(f"{y.group(0) if y else ''} & {lab} & \\texttt{{{models}}} & ${cost.replace(',', '{,}').replace('--', chr(92) + 'text{--}')}{mark}$ \\\\")
    lines += [r"\bottomrule", r"\end{tabular}}", r"\end{table}", ""]
    (OUT / "tab_api_cost.tex").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
