"""LLMs vs other systems per configuration (Section 7.4).

    <annotation_metrics venv>/python -I 08_llm_vs_others.py     # after 04 and 02 --source records

LLM: decoder-only large language model (GPT-3/3.5/4, ChatGPT, LLaMA and its derivatives, Baichuan2). Encoder-decoder
models (T5, Flan-T5, BART: REBEL, InstructUIE, RAG4RE) and GLM (DeepStruct) count among the other systems.
data/llm_verified.csv: best LLM results per configuration, read in the papers' tables (79 candidates
checked by hand, 35 correct as extracted, 9 corrected, the others from another dataset, subset or metric),
with a comparability flag: "no" when the protocol differs from the standard one of the configuration
(test subset, synthetic or k-shot training data, other metric, scores copied from a survey table).
Best other system: best checked or corroborated result of benchmark_records.csv whose system is not an LLM.
Outputs: outputs/llm_vs_others.csv, outputs/fig_llm_vs_others.pdf/.png
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()

HERE = Path(__file__).resolve().parent
OUT, DATA = HERE / "outputs", HERE / "data"
LLM_NAMES = re.compile(r"yayi|lmrc|distill|llama|gpt|chatgpt|davinci|baichuan|mistral|qwen|leap", re.I)
ORDER = [("Triple F1", ["NYT24-exact"]), ("End-to-end F1", ["CoNLL04", "SciERC", "ADE"]),
         ("Classification F1", ["SemEval2010T8", "TACRED", "TACREV", "Re-TACRED", "ChemProt", "DDI"]),
         ("Document F1", ["DocRED", "Re-DocRED", "CDR", "GDA"])]
LABEL = {"NYT24-exact": "NYT, exact", "ACE2005": "ACE05", "SemEval2010T8": "SemEval-2010 T8", "DDI": "DDI 2013"}
COL = {"other": "#5E5852", "fine-tuned": "#E07B00", "in-context": "#D9A900"}
INK, INK2, MUTED, GRID = "#2B2723", "#5E5852", "#8C847B", "#E8E3DC"


def main() -> None:
    other = {}
    for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8")):
        # Flan-T5 trained with GPT-3-generated explanations is an encoder-decoder: not an LLM row despite its name
        if "unverified" in r["status"] or "dropped" in r["status"] or (LLM_NAMES.search(r["model"]) and not re.search(r"flan|t5", r["model"], re.I)):
            continue
        s = float(r["score"])
        if s > other.get(r["config"], (0, ""))[0]:
            other[r["config"]] = (s, r["model"], r["year"])
    llm = {}
    for r in csv.DictReader((DATA / "llm_verified.csv").open(encoding="utf-8")):
        if r["architecture"] != "decoder-only":  # checked non-decoder results join the other systems
            if r["comparable"] == "yes" and r["setting_class"] == "fine-tuned" and float(r["score"]) > other.get(r["config"], (0,))[0]:
                other[r["config"]] = (float(r["score"]), f"{r['system']} ({r['llm']})", "")
            continue
        k = (r["config"], r["setting_class"])
        cur = llm.get(k)
        # best comparable result first; a non-comparable one only if no comparable result exists
        key = (r["comparable"] == "yes", float(r["score"]))
        if cur is None or key > (cur["comparable"] == "yes", float(cur["score"])):
            llm[k] = r
    rows, labels, out = [], [], []
    for fam, cs in ORDER:
        for c in cs:
            rows.append(c)
            labels.append(LABEL.get(c, c))
            o = other.get(c)
            out.append(dict(config=c, family=fam, best_other=o[0] if o else "", other_system=o[1] if o else "",
                            **{f"llm_{cls}": llm[(c, cls)]["score"] if (c, cls) in llm else "" for cls in ("fine-tuned", "in-context")},
                            **{f"llm_{cls}_system": f"{llm[(c, cls)]['system']} ({llm[(c, cls)]['llm']}, {llm[(c, cls)]['size']})"
                               if (c, cls) in llm else "" for cls in ("fine-tuned", "in-context")},
                            **{f"llm_{cls}_comparable": llm[(c, cls)]["comparable"] if (c, cls) in llm else ""
                               for cls in ("fine-tuned", "in-context")}))
    with (OUT / "llm_vs_others.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 7, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": INK2, "ytick.color": INK2})
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    y = 0
    yticks, ylabels = [], []
    for fam, cs in ORDER:
        ax.text(-1, y - 0.6, fam, fontsize=6.5, color=INK, fontweight="bold", va="center")
        for c in cs:
            pts = []
            if c in other:
                pts.append(other[c][0])
                ax.scatter(other[c][0], y, s=40, marker="o", color=COL["other"], zorder=3, edgecolors="white", lw=0.6)
            for cls, mk in (("fine-tuned", "s"), ("in-context", "^")):
                r = llm.get((c, cls))
                if not r:
                    continue
                s = float(r["score"])
                pts.append(s)
                comp = r["comparable"] == "yes"
                ax.scatter(s, y, s=40, marker=mk, zorder=4, linewidths=1.2, edgecolors=COL[cls],
                           facecolors=COL[cls] if comp else "white")
            if pts:
                ax.plot([min(pts), max(pts)], [y, y], color=GRID, lw=1.5, zorder=2)
            yticks.append(y)
            ylabels.append(LABEL.get(c, c))
            y += 1
        y += 0.8
    ax.set_yticks(yticks)
    ax.set_yticklabels(ylabels)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Best reported score (F1, test set; checked against the papers)")
    ax.grid(axis="x", color=GRID, lw=0.5, zorder=0)
    ax.tick_params(axis="y", length=0)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    h = [plt.Line2D([], [], ls="", marker="o", ms=6, color=COL["other"], label="best other system (encoder or encoder-decoder, supervised)"),
         plt.Line2D([], [], ls="", marker="s", ms=6, color=COL["fine-tuned"], label="best decoder LLM, fine-tuned"),
         plt.Line2D([], [], ls="", marker="^", ms=6, color=COL["in-context"], label="best decoder LLM, prompted (zero/few-shot)"),
         plt.Line2D([], [], ls="", marker="s", ms=6, mfc="white", mec=MUTED, label="hollow: different protocol (subset, k-shot or synthetic data, other metric)")]
    fig.legend(handles=h, loc="lower center", ncol=2, frameon=False, fontsize=6.3, bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_llm_vs_others.{ext}", dpi=200, bbox_inches="tight")
    for r in out:
        print(r["config"], r["best_other"], r["other_system"], "| FT", r["llm_fine-tuned"], r["llm_fine-tuned_comparable"],
              "| ICL", r["llm_in-context"], r["llm_in-context_comparable"])


if __name__ == "__main__":
    main()
