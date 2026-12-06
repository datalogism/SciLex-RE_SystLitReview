"""Saturation trajectories: the index recomputed year by year (Section 7.3).

    <annotation_metrics venv>/python -I 07_trajectory.py     # after 04 and 02 --source records

Akhtar et al. (2026) compute one index per benchmark from a single leaderboard snapshot and leave its
evolution over time to future work; Brenndoerfer (2026) describes saturation as a trajectory, along which
the scores of the best systems converge (variance collapse). For every configuration of Table 13 and every
year y, we take the systems reported up to y (year of the system's paper, or of its first report for a
baseline) and compute:
  - S_y: saturation index of the k = min(5, m_y) best scores (alpha = 0.5), when m_y >= 3;
  - spread_y: standard deviation of the k best scores (variance collapse when it shrinks towards
    the sampling error of the test set, SE(s_1) with alpha = 1).
Outputs: outputs/trajectory.csv, outputs/fig_trajectory.pdf/.png (line charts, one row per family of benchmarks).
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sys as _sys; from pathlib import Path as _P; _sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import figstyle; figstyle.apply()
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
YEARS = list(range(2019, 2026))
FAMILIES = [("Triples", ["NYT24-exact", "NYT24-partial", "NYT29", "NYT11-HRL", "WebNLG-exact", "WebNLG-partial"]),
            ("End-to-end", ["ACE2005", "CoNLL04", "SciERC", "ADE"]),
            ("Classif.", ["SemEval2010T8", "TACRED", "ChemProt", "DDI"]),
            ("Document", ["DocRED", "DocRED-DS", "Re-DocRED", "CDR", "GDA"]),
            ("Few-shot", ["FewRel-5w1s", "FewRel-5w5s", "FewRel-10w1s", "FewRel-10w5s"])]
LABEL = {"NYT24-exact": "NYT, exact", "NYT24-partial": "NYT*, partial", "NYT29": "NYT10-HRL", "NYT11-HRL": "NYT11-HRL",
         "WebNLG-exact": "WebNLG, exact", "WebNLG-partial": "WebNLG*, partial", "TACRED": "TACRED", "SemEval2010T8": "SemEval-2010 T8",
         "DocRED": "DocRED", "DocRED-DS": "DocRED + distant", "Re-DocRED": "Re-DocRED", "FewRel-5w1s": "FewRel 5w1s",
         "FewRel-5w5s": "FewRel 5w5s", "FewRel-10w1s": "FewRel 10w1s", "FewRel-10w5s": "FewRel 10w5s", "ACE2005": "ACE05",
         "SciERC": "SciERC", "CoNLL04": "CoNLL04", "ADE": "ADE", "CDR": "CDR", "GDA": "GDA", "ChemProt": "ChemProt", "DDI": "DDI 2013"}
INK, INK2, MUTED = "#2B2723", "#5E5852", "#8C847B"


def index(scores, n, alpha=0.5, k=5):
    top = sorted(scores, reverse=True)[:k]
    s1, sk = top[0], top[-1]
    se = lambda s: math.sqrt(s * (1 - s) / n ** alpha)  # noqa: E731
    r = (s1 - sk) / math.sqrt(se(s1) ** 2 + se(sk) ** 2)
    return math.exp(-r * r), top


def main() -> None:
    res = {r["config"]: r for r in json.load((OUT / "saturation_records.json").open(encoding="utf-8")) if "S" in r}
    pts = {}
    for r in csv.DictReader((OUT / "benchmark_records.csv").open(encoding="utf-8")):
        if r["config"] in res and "unverified" not in r["status"] and "dropped" not in r["status"]:
            pts.setdefault(r["config"], []).append((int(r["year"]), float(r["score"]) / 100))
    configs = [c for _, cs in FAMILIES for c in cs if c in res]
    S = {c: {} for c in configs}
    SD = {c: {} for c in configs}
    rows = []
    for c in configs:
        n = res[c]["n"]
        for y in YEARS:
            sc = [s for yy, s in pts[c] if yy <= y]
            if len(sc) < 3:
                continue
            s, top = index(sc, n, k=min(5, len(sc)))
            mean = sum(top) / len(top)
            sd = math.sqrt(sum((t - mean) ** 2 for t in top) / (len(top) - 1))
            noise = math.sqrt(top[0] * (1 - top[0]) / n)
            S[c][y], SD[c][y] = s, sd
            rows.append(dict(config=c, year=y, m=len(sc), k=len(top), best=round(top[0], 4), S=round(s, 3),
                             top_sd=round(sd, 4), sampling_se=round(noise, 4), sd_over_se=round(sd / noise, 1)))
    with (OUT / "trajectory.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # Line charts (temporal evolution): one row per family of benchmarks, S_y on the left, spread on the right.
    # Colours follow the configuration within its family (fixed order), with a marker shape as second encoding,
    # and every line is labelled directly at its last point.
    PAL = ["#E07B00", "#5E5852", "#D9A900", "#9C3F00", "#A8A096", "#7D6200"]
    MARK = ["o", "s", "^", "D", "v", "P"]
    GRID = "#E8E3DC"
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 6.5, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    fams = [(name, [c for c in cs if c in res]) for name, cs in FAMILIES]
    fams = [(n, cs) for n, cs in fams if cs]
    fig, axes = plt.subplots(len(fams), 2, figsize=(7.2, 1.55 * len(fams) + 0.5), sharex=True,
                             gridspec_kw={"wspace": 0.42, "hspace": 0.32})
    sd_max = max(v for c in configs for v in SD[c].values()) * 100

    def spread_labels(ys, lo, hi, gap):
        order_ = sorted(range(len(ys)), key=lambda i: ys[i])
        pos = [0.0] * len(ys)
        last = lo - gap
        for i in order_:
            pos[i] = max(ys[i], last + gap)
            last = pos[i]
        over = last - hi
        if over > 0:
            for i in order_:
                pos[i] -= over
        return pos

    for r, (fam, cs) in enumerate(fams):
        for col, (data, scale, ylim, gap) in enumerate(((S, 1, (0, 1.02), 0.085), (SD, 100, (0, sd_max * 1.05), sd_max * 0.085))):
            ax = axes[r, col]
            ends = []
            for k, c in enumerate(cs):
                ys = [(y, data[c][y] * scale) for y in YEARS if y in data[c]]
                if not ys:
                    continue
                ax.plot([y for y, _ in ys], [v for _, v in ys], color=PAL[k], lw=1.6, marker=MARK[k], ms=3.2,
                        markeredgecolor="white", markeredgewidth=0.5, zorder=3)
                ends.append((ys[-1][0], ys[-1][1], LABEL[c], PAL[k], MARK[k]))
            pos = spread_labels([e[1] for e in ends], ylim[0], ylim[1], gap)
            for (x, y, lab, colr, mk), py in zip(ends, pos):  # label = line's marker + name, at the line's end
                ax.plot([YEARS[-1] + 0.45], [py], marker=mk, ms=3.6, color=colr, markeredgecolor="white",
                        markeredgewidth=0.5, clip_on=False, zorder=4)
                ax.text(YEARS[-1] + 0.7, py, lab, va="center", fontsize=5.8, color=INK2)
            if col == 0:
                ax.axhspan(0.7, 1.02, color="#F6EEE4", lw=0, zorder=0)
                for th in (0.3, 0.7):
                    ax.axhline(th, color=MUTED, lw=0.6, ls="--", zorder=1)
                ax.set_yticks([0, 0.3, 0.7, 1])
                ax.set_ylabel(fam, fontsize=7, color=INK, rotation=0, ha="right", va="center", labelpad=6)
            ax.set_ylim(*ylim)
            ax.set_xlim(YEARS[0] - 0.3, YEARS[-1] + 2.4)
            ax.set_xticks(YEARS)
            ax.grid(axis="y", color=GRID, lw=0.4)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
    axes[0, 0].set_title(r"(a) Saturation index $S_y$ (top five, $\alpha=0.5$)", loc="left", fontsize=7.4, color=INK)
    axes[0, 1].set_title("(b) Spread of the five best scores (SD, F1 points)", loc="left", fontsize=7.4, color=INK)
    axes[0, 0].text(YEARS[0] - 0.2, 0.86, "saturated or stagnant", fontsize=5.6, color=MUTED, va="center")
    for ax in axes[-1]:
        ax.set_xticklabels([str(y) for y in YEARS], fontsize=6)
    fig.text(0.5, 0.06, "Year: systems reported up to that year (at least three systems)", ha="center", fontsize=6.3, color=MUTED)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_trajectory.{ext}", dpi=200, bbox_inches="tight")
    print(f"written {len(rows)} rows; outputs/fig_trajectory.pdf/.png")


if __name__ == "__main__":
    main()
