"""Per-dimension agreement of the V6 cross-annotation study (first version), in the article's style.

Replaces the three PNG figures of the first version (krippendorff_masi_<subset>.png) with PDFs
drawn from data/v6_agreement.csv: one bar per dimension (alpha > 0.1, as in the first version),
coloured by the agreement level, with the 0.67 (tentative) and 0.80 (reliable) thresholds.

Outputs: outputs/figures/fig_v6_agreement_<surveys|models|datasets>.pdf
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply(base_size=8)

HERE = Path(__file__).resolve().parent
FIG = HERE / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
CMAP = figstyle.alpha_cmap()


def pretty(dim: str) -> str:
    return dim.replace("_", " ").title().replace(" ", "")


def main() -> None:
    rows = list(csv.DictReader((HERE / "data" / "v6_agreement.csv").open(encoding="utf-8")))
    for subset, name in [("surveys_subset", "surveys"), ("models_subset", "models"), ("datasets_subset", "datasets")]:
        rs = sorted([r for r in rows if r["doc_type"] == subset and r["alpha"] and float(r["alpha"]) > 0.1],
                    key=lambda r: -float(r["alpha"]))
        if not rs:
            print("no rows for", subset)
            continue
        fig, ax = plt.subplots(figsize=(7.2, 2.3))
        xs = range(len(rs))
        vals = [float(r["alpha"]) for r in rs]
        ax.bar(xs, vals, color=[CMAP(max(0.0, min(1.0, v))) for v in vals], width=0.7, edgecolor="none")
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=6, color=figstyle.INK2)
        ax.axhline(0.667, ls="--", lw=0.8, color=figstyle.S2, label="Tentative (0.67)")
        ax.axhline(0.80, ls="--", lw=0.8, color=figstyle.S3, label="Reliable (0.80)")
        ax.set_xticks(list(xs))
        ax.set_xticklabels([pretty(r["dim"]) for r in rs], rotation=40, ha="right", fontsize=6.5)
        ax.set_ylim(0, 1.12)
        ax.set_ylabel(r"Krippendorff's $\alpha$ (MASI)")
        ax.grid(axis="y")
        ax.set_axisbelow(True)
        ax.legend(loc="upper right", fontsize=6.5, ncol=2)
        fig.tight_layout()
        fig.savefig(FIG / f"fig_v6_agreement_{name}.pdf", bbox_inches="tight")
        plt.close(fig)
        print("wrote", f"fig_v6_agreement_{name}.pdf", len(rs), "dimensions")


if __name__ == "__main__":
    main()
