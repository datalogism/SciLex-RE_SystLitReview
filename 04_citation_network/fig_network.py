"""Static figure of the citations between the papers of the review (Section 4.1).

    <SciLEx venv>/python fig_network.py      # after core_view.py

Reads data_core.json (review papers, their layout and the citations between them) and draws the papers linked to at
least one other review paper, coloured by contribution type (palette of figstyle.py; a paper of several types takes the first of PRIORITY) and sized by the citations they
receive from the other review papers; the most cited are labelled (ShortTitle_Year / FirstAuthor_Year).
Output: fig_network.pdf / .png (copied to src/img/fig_network.pdf for the article).
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import figstyle  # noqa: E402

figstyle.apply(9)
COLOURS = {"model": figstyle.MAIN, "dataset": figstyle.S2, "survey": figstyle.S3, "benchmark": figstyle.REF}
NAMES = {"model": "Models", "dataset": "Datasets", "survey": "Surveys", "benchmark": "Benchmarks"}
N_LABELS = 16
PRIORITY = ["dataset", "model", "benchmark", "survey"]  # colour of a paper filed under several types


def main_type(n: dict) -> str:
    ts = n["attributes"]["typeofpaper"].split("/")
    return next((t for t in PRIORITY if t in ts), ts[0])


def main() -> None:
    d = json.loads((HERE / "data_core.json").read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in d["nodes"]}
    edges = [(e["source"], e["target"]) for e in d["edges"] if e["source"] in nodes and e["target"] in nodes]
    linked = {x for e in edges for x in e}
    cited = Counter(t for _, t in edges)
    shown = [n for i, n in nodes.items() if i in linked]
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    for s, t in edges:
        a, b = nodes[s], nodes[t]
        ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color=figstyle.LIGHT, lw=0.35, alpha=0.5, zorder=1)
    order = sorted(shown, key=lambda n: cited[n["id"]])
    for n in order:
        t = main_type(n)
        ax.scatter(n["x"], n["y"], s=8 + 6 * cited[n["id"]], color=COLOURS.get(t, figstyle.OTHER),
                   edgecolor="white", linewidth=0.4, zorder=2)
    for n in sorted(shown, key=lambda n: -cited[n["id"]])[:N_LABELS]:
        r = math.sqrt(8 + 6 * cited[n["id"]]) / 2
        ax.annotate(n["label"], (n["x"], n["y"]), xytext=(r * 0.6 + 2, r * 0.6 + 2), textcoords="offset points",
                    fontsize=7, color=figstyle.INK, zorder=3)
    counts = Counter(main_type(n) for n in shown)
    for t in ("model", "dataset", "survey", "benchmark"):
        ax.scatter([], [], s=30, color=COLOURS[t], label=f"{NAMES[t]} ({counts[t]})")
    ax.legend(loc="lower left", fontsize=8, handletextpad=0.3, borderaxespad=0.2)
    ax.set_axis_off()
    ax.invert_yaxis()  # screen coordinates of the d3 layout
    ax.set_aspect("equal")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(HERE / f"fig_network.{ext}", dpi=300, bbox_inches="tight")
    print(f"{len(shown)} papers linked to another review paper, {len(edges)} citations; by type {dict(counts)}")


if __name__ == "__main__":
    main()
