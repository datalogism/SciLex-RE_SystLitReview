"""Loaders shared by the analysis scripts (standard library only). Inputs: ./data."""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from agreement import Value, norm

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)

GOLD_V1_EXPORTED_AT = "2026-11-14T23:22:01"  # data/MANIFEST.json -> gold_manifest.exported_at
NO_VALUE = {"?"}  # "to fill in" placeholder, not a code

# Contribution types. Benchmark papers are distinguished from dataset papers; the grid has
# no benchmark column, so a benchmark paper is coded on every dimension that applies to
# dataset or model papers.
PAPER_TYPES = ["surveys", "datasets", "models", "benchmarks"]
TYPE_OF_LABEL = {"Model or Method": "models", "Dataset": "datasets", "Benchmark": "benchmarks",
                 "Review or State of the art": "surveys"}


def type_of_campaign(campaign: str, paper_type: str = "") -> str:
    """Contribution type of a SciLEx campaign (benchmark campaigns -> 'benchmarks')."""
    c = campaign.lower()
    if c.startswith("benchmark"):
        return "benchmarks"
    if c.startswith("survey"):
        return "surveys"
    if c.startswith("dataset"):
        return "datasets"
    if c.startswith("model"):
        return "models"
    return paper_type or "other"


def applies_to(grid_row: dict) -> set[str]:
    """Contribution types a V7 dimension applies to."""
    types = {t for t in ("surveys", "datasets", "models") if grid_row.get(t, "").strip()}
    if types & {"datasets", "models"}:
        types.add("benchmarks")
    return types

# Readable model names for the tables
MODEL_LABELS = {
    "gliner2:fastino/GLiNER2.5-Decide@bm25": "GLiNER2 (BM25 passages)",
    "gliner2:fastino/GLiNER2.5-Decide@rerank": "GLiNER2 (reranked passages)",
    "gliner2:fastino/GLiNER2.5-Decide@hybrid": "GLiNER2 (hybrid passages)",
    "gliner2:fastino/GLiNER2.5-Decide": "GLiNER2",
    "openrouter:deepseek/deepseek-v4.1-flash@reasoning=none,provider=Baidu": "DeepSeek V4.1 Flash",
    "openrouter:deepseek/deepseek-v4.1-flash@reasoning=none": "DeepSeek V4.1 Flash (no reasoning)",
    "openrouter:deepseek/deepseek-v4.1-flash": "DeepSeek V4.1 Flash (reasoning)",
    "openrouter:anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
    "claude:claude-opus-5-5": "Claude Opus 5.5",
}


def label(model: str) -> str:
    return MODEL_LABELS.get(model, model)


def read_csv(name: str) -> list[dict]:
    with (DATA / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_jsonl(name: str) -> list[dict]:
    with (DATA / name).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def gold_v1() -> dict[tuple[str, str], tuple[str, Value]]:
    """(zotero key, tag) -> (paper type, normalised human value set)."""
    return {(r["key"], r["tag"]): (type_of_campaign(r["campaign"], r["paper_type"]), norm(r["values"].split("|")))
            for r in read_csv("gold_v1.csv")}


def gold_paper_ids() -> dict[str, set[str]]:
    """zotero key -> SciLEx paper ids that may designate it ('doi:...', 'title:...')."""
    ids = {}
    for r in read_csv("gold_v1_papers.csv"):
        s = set()
        if r["doi"]:
            s.add("doi:" + r["doi"].lower())
        if r["title"]:
            s.add("title:" + " ".join(r["title"].lower().split()))
        ids[r["key"]] = s
    return ids


def decisions() -> list[dict]:
    return read_jsonl("expert_decisions.jsonl")


def proposal_cells_before(cutoff: str) -> set[tuple[str, str]]:
    """(SciLEx paper id, tag) of the cells on which the expert decided an LLM proposal
    before ``cutoff`` (ISO time): such human codes started from a model answer."""
    return {(d["paper_key"].lower() if d["paper_key"].startswith("doi:") else d["paper_key"], d["dimension"])
            for d in decisions() if d["at"] < cutoff}


def model_answers() -> dict[str, dict[tuple[str, str], Value]]:
    """model -> (zotero key, tag) -> value set (only answers that address the TAG)."""
    out: dict[str, dict] = defaultdict(dict)
    for r in read_jsonl("model_answers.jsonl"):
        if r.get("addressed") and r.get("values"):
            out[r["model"]][(r["paper_key"], r["tag"])] = norm(r["values"])
    return out


def grid() -> dict[str, dict]:
    return {r["tag"]: r for r in read_csv("grid_v7.csv")}


def fmt(x: float, digits: int = 2) -> str:
    return "--" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{digits}f}"


def write_csv(name: str, rows: list[dict]) -> Path:
    path = OUT / name
    with path.open("w", newline="", encoding="utf-8") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return path


def tex_escape(s: str) -> str:
    return (str(s).replace("\\", "/").replace("&", r"\&").replace("%", r"\%")
            .replace("_", r"\_").replace("#", r"\#"))


def write_tex_table(name: str, header: list[str], rows: list[list], caption: str, label: str,
                    align: str | None = None, size: str = r"\footnotesize") -> Path:
    align = align or "l" + "r" * (len(header) - 1)
    lines = [r"\begin{table}[ht!]", r"\centering", size,
             r"\caption{" + caption + "}", r"\label{" + label + "}",
             r"\begin{tabular}{" + align + "}", r"\toprule",
             " & ".join(r"\textbf{" + h + "}" for h in header) + r" \\", r"\midrule"]
    for row in rows:
        if row == "midrule":
            lines.append(r"\midrule")
        else:
            lines.append(" & ".join(str(c) for c in row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    path = OUT / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
