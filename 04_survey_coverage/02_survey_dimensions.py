"""What the surveys of the corpus cover, from their V7 annotation (Table tab:survey_dimensions).

    python 02_survey_dimensions.py

Reads the 27 surveys compared in 01_coverage.py (data/corpus.csv) and their V7 codes in the
release export (../00_corpus/corpus.bib, matched on DOI then title): survey type,
methodology, coverage period, tasks, Semantic Web coverage, dataset-model interaction and the
additional aspects reported (cost, code availability, evaluation critique, LLM extraction).
Writes outputs/tab_survey_dimensions.tex and outputs/survey_dimensions.json.
Standard library only.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, OUT = HERE / "data", HERE / "outputs"
BIB = HERE.parent / "00_corpus" / "corpus.bib"
ARTICLE_BIB = HERE.parent / "00_corpus" / "article_references.bib"
SURVEYS = eval(re.search(r"SURVEYS = (\[.*?\])", (HERE / "01_coverage.py").read_text(encoding="utf-8"), re.S).group(1))
FIRST_VERSION_SLR = eval(re.search(r"FIRST_VERSION_SLR = (\{.*?\})", (HERE / "01_coverage.py").read_text(encoding="utf-8"), re.S).group(1))
TASKS = ["NER", "CR", "ET", "EL", "RI", "RC", "RE"]
DIMS = ["SURVEY_TYPE", "SURVEY_METHODOLOGY", "SURVEY_METHODO_BIN", "TASK", "COVERAGE_START", "COVERAGE_END",
        "SW_COVERAGE", "DATASET_MODEL_INTERACTION", "REPORTS"]


def norm_doi(d: str) -> str:
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return "" if d in ("", "na", "nan") else d


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def unlatex(s: str) -> str:
    s = s.replace(r"\textasciicircum{}", "^").replace(r"\_", "_").replace(r"\&", "&")
    s = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", s)
    return re.sub(r"\s+", " ", s.replace("{", "").replace("}", "")).strip()


def read_bib(path: Path) -> list[dict]:
    text, out, i = path.read_text(encoding="utf-8"), [], 0
    field = re.compile(r"\s*(\w+)\s*=\s*")
    while (i := text.find("@", i)) >= 0:
        j, k = text.find("{", i), text.find(",", text.find("{", i))
        if j < 0 or k < 0:
            break
        e, pos = {}, k + 1
        while (m := field.match(text, pos)):
            pos = m.end()
            if text[pos] == "{":
                depth, start = 0, pos
                while True:
                    depth += {"{": 1, "}": -1}.get(text[pos], 0)
                    pos += 1
                    if depth == 0:
                        break
                e[m.group(1).lower()] = text[start + 1:pos - 1]
            else:
                m2 = re.compile(r"[^,}]*").match(text, pos)
                e[m.group(1).lower()], pos = m2.group(0), m2.end()
            m3 = re.compile(r"\s*,").match(text, pos)
            if not m3:
                break
            pos = m3.end()
        out.append(e)
        i = pos
    return out


def codes(e: dict) -> dict[str, list[str]]:
    tags = [unlatex(t) for t in re.split(r",\s*(?=[A-Za-z])", e.get("keywords", "")) if t.strip()]
    if "task" in e and not any(t.startswith("TASK:") for t in tags):
        tags += ["TASK:" + v.strip() for v in unlatex(e["task"]).split(",") if v.strip()]
    d = defaultdict(list)
    for t in tags:
        a, _, b = t.partition(":")
        b = b.strip()
        if a in DIMS and b and b not in d[a]:
            d[a].append(b)
    return d


def main() -> None:
    corpus = {r["zotero_key"]: r for r in csv.DictReader((DATA / "corpus.csv").open(encoding="utf-8"))}
    bib = read_bib(BIB)
    by_doi = {norm_doi(e.get("doi")): e for e in bib if norm_doi(e.get("doi"))}
    by_title = {norm_title(unlatex(e.get("title", ""))): e for e in bib}
    cite = {}
    for e in re.split(r"\n@", ARTICLE_BIB.read_text(encoding="utf-8")):
        k, d = re.match(r"\w+\{([^,]+),", e), re.search(r"doi\s*=\s*\{([^}]+)\}", e, re.I)
        t = re.search(r"\btitle\s*=\s*\{(.*?)\},?\n", e, re.S)
        if k and d:
            cite.setdefault(norm_doi(d.group(1)), k.group(1).strip())
        if k and t:  # fallback on the title (entries without a DOI)
            cite.setdefault(norm_title(unlatex(t.group(1))), k.group(1).strip())

    proposed_file = DATA / "proposed_codes.json"
    proposed = json.loads(proposed_file.read_text(encoding="utf-8")) if proposed_file.exists() else {}
    # codes of the review frozen by 00_freeze_inputs.py --from-scilex (validated tags), else the release export
    live_file = DATA / "survey_codes.json"
    live = json.loads(live_file.read_text(encoding="utf-8")) if live_file.exists() else None
    rows = []
    for key in SURVEYS:
        r = corpus[key]
        useful = lambda v: [x for x in v if x not in ("?", "NA", "NSP", "Nsp", "")]
        if live is not None:
            c = defaultdict(list, {k: v for k, v in live.get(key, {}).items() if k in DIMS})
        else:
            e = by_doi.get(norm_doi(r["doi"])) or by_title.get(norm_title(r["title"])) or {}
            c = codes(e)
        is_proposed = False
        if key in proposed:  # codes read from the full text, pending expert validation: fill the dimensions
            for k, v in proposed[key].items():  # the expert has not coded yet
                if k in DIMS and not useful(c[k]) and v:
                    c[k] = list(v)
                    if k in ("SURVEY_TYPE", "SURVEY_METHODOLOGY", "TASK", "SW_COVERAGE", "DATASET_MODEL_INTERACTION", "REPORTS"):
                        is_proposed = True
        coded = bool(useful(c["SURVEY_TYPE"]))
        tasks = {t.upper() for t in useful(c["TASK"])}
        rows.append({
            "key": key, "year": int(r["year"]), "title": r["title"], "doi": norm_doi(r["doi"]),
            "cite": cite.get(norm_doi(r["doi"])) or cite.get(norm_title(r["title"]), ""), "coded": coded,
            "proposed": is_proposed,
            "first_version_slr": key in FIRST_VERSION_SLR,
            "type": useful(c["SURVEY_TYPE"]),
            "slr": (useful(c["SURVEY_METHODOLOGY"]) or (["V6"] if "1" in c["SURVEY_METHODO_BIN"] else [])),
            "period": "--".join(x for x in (useful(c["COVERAGE_START"])[:1] + useful(c["COVERAGE_END"])[:1])),
            "tasks": sorted(t for t in tasks if t in TASKS),
            "other_tasks": sorted(t for t in tasks if t not in TASKS),
            "sw": useful(c["SW_COVERAGE"]), "dm": useful(c["DATASET_MODEL_INTERACTION"]),
            "reports": [x for x in useful(c["REPORTS"]) if x != "0"],
        })
    rows.sort(key=lambda r: (r["year"], r["title"]))
    coded = [r for r in rows if r["coded"]]
    count = lambda f: dict(Counter(v for r in coded for v in f(r)))
    summary = {
        "surveys": len(rows), "coded": len(coded), "of_which_proposed": [r["title"] for r in coded if r["proposed"]],
        "not_coded": [r["title"] for r in rows if not r["coded"]],
        "type": count(lambda r: r["type"]), "slr": count(lambda r: r["slr"] or ["None"]),
        "tasks": count(lambda r: r["tasks"]), "with_other_tasks": sum(1 for r in coded if r["other_tasks"]),
        "all_seven_tasks": [r["title"] for r in coded if len(r["tasks"]) == len(TASKS)],
        "sw_coverage": count(lambda r: r["sw"] or ["not coded"]),
        "dataset_model_interaction": count(lambda r: r["dm"] or ["not coded"]),
        "reports": count(lambda r: r["reports"]),
        "reports_none_of_cost_code": sum(1 for r in coded if not {"Cost", "CodeAvailability"} & set(r["reports"])),
        "with_period": sum(1 for r in coded if r["period"]),
        "rows": rows,
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "survey_dimensions.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")

    tick = r"\checkmark"
    letters = {"Qualitative": "Q", "ResultsCompilation": "R", "Experimental": "E"}
    level = {"Central": "C", "Section": "S", "Mention": "M", "None": "",
             "Experimental": "E", "Analytical": "A"}

    def esc(t: str) -> str:
        return t.replace("&", r"\&").replace("_", r"\_").replace("%", r"\%")

    lines = [
        "% Generated by supplementary_files/survey_coverage/02_survey_dimensions.py -- do not edit by hand.",
        r"\begin{sidewaystable}", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{4pt}",
        r"\renewcommand{\arraystretch}{1.25}",
        r"\caption{\textcolor{green!50!black}{What the surveys of our corpus cover, as coded with the V7 grid. "
        r"\textbf{Type}: Q qualitative (classifies approaches), R compiles results reported by other papers, E runs "
        r"its own experiments. \textbf{SLR}: the survey follows a systematic literature review methodology, i.e.\ it "
        r"reports at least part of its protocol (queries, sources, criteria, selection flow). \textbf{Tasks covered}: "
        r"NER, coreference resolution (CR), entity typing (ET), entity linking (EL), relation identification (RI), "
        r"relation classification (RC), end-to-end relation extraction (RE), other tasks (e.g.\ event extraction). "
        r"\textbf{SW}: Semantic Web coverage; \textbf{D--M}: analysis of how datasets affect models (C central, "
        r"S dedicated section, E experimental, A analytical, M passing mention). "
        r"\textbf{Discusses}: computational cost, code availability, evaluation limits, extraction with LLMs. "
        r"\upd{\textbf{Papers of our corpus cited}: share of the dataset and model papers of our corpus published up to "
        r"the year of the survey that it cites (references matched through Semantic Scholar identifiers and titles; "
        r"Section~\ref{sec:surveys}).}}}",
        r"\label{tab:survey_dimensions}",
        r"\resizebox{\textheight}{!}{",
        r"\begin{tabular}{r l c c | " + "c " * (len(TASKS) + 1) + r"| c c | c c c c | r r}", r"\toprule",
        r" & & & & \multicolumn{" + str(len(TASKS) + 1) + r"}{c|}{\textbf{Tasks covered}} & & & "
        r"\multicolumn{4}{c|}{\textbf{Discusses}} & \multicolumn{2}{c}{\upd{\textbf{Papers of our corpus cited}}} \\",
        r"\textbf{Year} & \textbf{Survey} & \textbf{Type} & \textbf{SLR} & "
        + " & ".join(rf"\textbf{{{t}}}" for t in TASKS) + r" & \textbf{other} & \textbf{SW} & \textbf{D--M} & "
        r"\textbf{Cost} & \textbf{Code} & \textbf{Eval.} & \textbf{LLM} & \upd{\textbf{Datasets}} & \upd{\textbf{Models}} \\",
        r"\midrule",
    ]
    ncols = 4 + len(TASKS) + 1 + 2 + 4 + 2
    # coverage of dataset and model papers (outputs of 01_coverage.py, run first)
    cov = {c["zotero_key"]: c for c in csv.DictReader((OUT / "survey_coverage.csv").open(encoding="utf-8"))}

    def share(c: dict, kind: str) -> str:
        n, d = int(c.get(f"{kind}_cited") or 0), int(c.get(f"{kind}_citable") or 0)
        return f"{round(100 * n / d)}" + rf"\% ({n}/{d})" if d else "--"
    for i, r in enumerate(rows):
        t = esc(r["title"])
        t = (t[:58].rstrip() + r"\ldots") if len(t) > 60 else t
        if r["cite"]:
            t += f"~\\cite{{{r['cite']}}}"
        shade = r"\rowcolor{black!6} " if i % 2 else ""
        if not r["coded"]:
            lines.append(shade + rf"{r['year']} & {t} & \multicolumn{{{ncols - 2}}}{{c}}{{\textit{{not yet coded}}}} \\")
            continue
        # binary: SURVEY_METHODOLOGY = FullSLR / PartialSLR, or the V6 binary code when there is no V7 code
        slr = tick if (r["slr"] or ["None"])[0] in ("FullSLR", "PartialSLR", "V6") else ""
        cells = ["+".join(letters[x] for x in ("Qualitative", "ResultsCompilation", "Experimental") if x in r["type"]),
                 slr]  # coverage period (r["period"]) no longer shown in the table
        cells += [tick if x in r["tasks"] else "" for x in TASKS]
        cells += [tick if r["other_tasks"] else ""]
        cells += [level.get(r["sw"][0], "") if r["sw"] else "", level.get(r["dm"][0], "") if r["dm"] else ""]  # none / not coded: blank
        cells += [tick if x in r["reports"] else "" for x in ("Cost", "CodeAvailability", "EvaluationCritique", "LLMExtraction")]
        cells += [share(cov.get(r["key"], {}), "datasets"), share(cov.get(r["key"], {}), "models")]
        lines.append(shade + f"{r['year']} & {t} & " + " & ".join(cells) + r" \\")
    # this review contains, by construction, every dataset and model paper of its corpus (same denominators as the columns)
    full = lambda kind: (lambda d: rf"100\% ({d}/{d})")(max(int(c.get(f"{kind}_citable") or 0) for c in cov.values()))
    ours = ["Q+R", tick] + [tick] * len(TASKS) + [tick, "S", "A"] + [tick] * 4 + [full("datasets"), full("models")]
    lines += [r"\midrule", r"2026 & \textbf{This Systematic Literature Review} & " + " & ".join(ours) + r" \\",
              r"\bottomrule", r"\end{tabular}}", r"\end{sidewaystable}", ""]
    (OUT / "tab_survey_dimensions.tex").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
