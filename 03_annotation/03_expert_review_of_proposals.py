"""How the domain expert reviewed the LLM / decision-model proposals (human-first workflow).

Every proposal shown in SciLEx was accepted, corrected or rejected by the expert. Per model
family and per dimension: counts and rates of each outcome, the mean MASI distance between
the proposed and the final value sets (how much the expert had to change), and
Krippendorff's alpha between proposal and final code ("post-editing agreement").

Caveat: the expert saw the proposal before deciding, so these figures measure how useful
the proposals were, not an independent agreement (anchoring effect); see 02 for the
independent comparison.

Outputs: proposals_by_model.csv, proposals_by_dim.csv, tab_proposals_by_model.tex,
         tab_proposals_by_dim.tex
"""

from __future__ import annotations

from collections import Counter, defaultdict

from agreement import alpha, masi, norm
from common import DATA, PAPER_TYPES, decisions, fmt, read_jsonl, tex_escape, type_of_campaign, write_csv, write_tex_table

MIN_DIM = 30  # dimensions with fewer decisions are grouped in the per-dimension table
BURST = 60    # decisions per minute above which a decision is counted as a bulk operation


def family(models: list[str]) -> str:
    fams = set()
    for m in models:
        if m.startswith("gliner2"):
            fams.add("GLiNER2")
        elif "deepseek" in m:
            fams.add("DeepSeek V4.1 Flash")
        elif "claude" in m:
            fams.add("Claude Opus 5.5" if "opus" in m else "Claude")
        else:
            fams.add(m)
    return " + ".join(sorted(fams)) if fams else "unknown"


def stats(ds: list[dict]) -> dict:
    c = Counter(d["outcome"] for d in ds)
    n = len(ds)
    units = [[norm(d["proposed"]), norm(d["human_values"])] for d in ds
             if d["outcome"] != "rejected" and d.get("human_values")]
    dist = [masi(a, b) for a, b in units]
    return {"decisions": n, "papers": len({d["paper_key"] for d in ds}),
            "accepted": c["accepted"], "corrected": c["corrected"], "rejected": c["rejected"],
            "accept_rate": c["accepted"] / n if n else 0, "correct_rate": c["corrected"] / n if n else 0,
            "reject_rate": c["rejected"] / n if n else 0,
            "mean_masi_change": sum(dist) / len(dist) if dist else float("nan"),
            "alpha_post_edit": alpha(units) if len(units) >= 2 else float("nan")}


def main() -> None:
    ds = decisions()
    for d in ds:
        d["family"] = family(d["models"])
        d["paper_type"] = type_of_campaign(d["campaign"])

    by_type = [{"paper_type": t, **stats([d for d in ds if d["paper_type"] == t])}
               for t in PAPER_TYPES + ["other"] if any(d["paper_type"] == t for d in ds)]
    write_csv("proposals_by_type.csv", [{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in by_type])
    write_tex_table("tab_proposals_by_type.tex",
                    ["Contribution type", "Papers", "Proposals", "Accepted", "Corrected", "Rejected", "Mean change"],
                    [[r["paper_type"].capitalize(), r["papers"], f"{r['decisions']:,}",
                      f"{100 * r['accept_rate']:.1f}\\%", f"{100 * r['correct_rate']:.1f}\\%",
                      f"{100 * r['reject_rate']:.1f}\\%", fmt(r["mean_masi_change"])] for r in by_type],
                    r"Expert review of the model proposals per contribution type (campaign). "
                    r"\emph{Other}: proposals on papers excluded by the eligibility rules.",
                    "tab:proposals_by_type")

    by_model = []
    for fam, group in sorted(defaultdict(list, {f: [d for d in ds if d["family"] == f]
                                                for f in {d["family"] for d in ds}}).items(),
                             key=lambda kv: -len(kv[1])):
        by_model.append({"model": fam, **stats(group)})
    by_model.append({"model": "All", **stats(ds)})
    write_csv("proposals_by_model.csv", [{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in by_model])
    write_tex_table("tab_proposals_by_model.tex",
                    ["Model", "Papers", "Proposals", r"Accepted", r"Corrected", r"Rejected", "Mean change"],
                    [[tex_escape(r["model"]), r["papers"], f"{r['decisions']:,}",
                      f"{100 * r['accept_rate']:.1f}\\%", f"{100 * r['correct_rate']:.1f}\\%",
                      f"{100 * r['reject_rate']:.1f}\\%", fmt(r["mean_masi_change"])]
                     for r in by_model],
                    r"Expert review of the model proposals in SciLEx (human-first rule). Mean change: "
                    r"average MASI distance between the proposed and the final value set (0 = kept as is).",
                    "tab:proposals_by_model")

    groups = defaultdict(list)
    for d in ds:
        groups[d["dimension"]].append(d)
    by_dim, tex = [], []
    for dim, group in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        s = stats(group)
        by_dim.append({"dimension": dim, **{k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}})
        if s["decisions"] >= MIN_DIM:
            tex.append([r"\texttt{" + tex_escape(dim) + "}", s["decisions"],
                        f"{100 * s['accept_rate']:.0f}\\%", f"{100 * s['correct_rate']:.0f}\\%",
                        fmt(s["mean_masi_change"]), fmt(s["alpha_post_edit"])])
    write_csv("proposals_by_dim.csv", by_dim)
    by_dim_type = []
    groups_t = defaultdict(list)
    for d in ds:
        groups_t[(d["paper_type"], d["dimension"])].append(d)
    for (ptype, dim), group in sorted(groups_t.items()):
        s = stats(group)
        by_dim_type.append({"paper_type": ptype, "dimension": dim,
                            **{k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}})
    write_csv("proposals_by_dim_type.csv", by_dim_type)
    tex.sort(key=lambda r: float(r[3].rstrip("\\%")), reverse=True)  # most corrected first
    write_tex_table("tab_proposals_by_dim.tex",
                    ["Dimension", "Proposals", "Accepted", "Corrected", "Mean change", r"$\alpha$ post-edit"],
                    tex,
                    r"Expert review of the proposals per V7 dimension (at least " + str(MIN_DIM) +
                    r" proposals), sorted by correction rate. $\alpha$ post-edit: Krippendorff's alpha "
                    r"(MASI) between proposal and final code.",
                    "tab:proposals_by_dim", size=r"\scriptsize")
    # Decisions recorded in bursts (more than BURST per minute) come from bulk operations
    # (e.g. a Zotero sync or a bulk accept), not from one-by-one review in the interface.
    per_minute = Counter(d["at"][:16] for d in ds)
    modes = defaultdict(list)
    for d in ds:
        modes["burst (>%d/min)" % BURST if per_minute[d["at"][:16]] > BURST else "individual"].append(d)
    write_csv("proposals_by_mode.csv", [{"mode": m, **{k: round(v, 3) if isinstance(v, float) else v
                                                         for k, v in stats(g).items()}}
                                        for m, g in sorted(modes.items())])
    for m, g in sorted(modes.items()):
        s = stats(g)
        print(f"{m:20} n={s['decisions']} accepted={s['accept_rate']:.3f} corrected={s['correct_rate']:.3f}")
    for r in by_model:
        print(r["model"], r["decisions"], round(r["accept_rate"], 3), round(r["correct_rate"], 3), round(r["mean_masi_change"], 3))
    round2(ds)


def round2(first: list[dict]) -> None:
    """Second round (Survey2026, Claude Opus 5.5 agent, 23-24 Nov 2026), reported apart from the first round."""
    if not (DATA / "expert_decisions_round2.jsonl").exists():
        return
    ds = read_jsonl("expert_decisions_round2.jsonl")
    seen = {(d["paper_key"].lower(), d["dimension"]) for d in first}
    per_minute = Counter(d["at"][:16] for d in ds)
    rows = [{"paper_type": t, **stats([d for d in ds if d["paper_type"] == t])}
            for t in PAPER_TYPES + ["other"] if any(d["paper_type"] == t for d in ds)]
    rows.append({"paper_type": "all", **stats(ds)})
    for r in rows:
        sub = [d for d in ds if r["paper_type"] in ("all", d["paper_type"])]
        r["redecided_cells"] = sum((d["paper_key"].lower(), d["dimension"]) in seen for d in sub)
        r["burst_decisions"] = sum(per_minute[d["at"][:16]] > BURST for d in sub)
    write_csv("proposals_round2_by_type.csv",
              [{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in rows])
    write_tex_table("tab_proposals_round2.tex",
                    ["Contribution type", "Papers", "Proposals", "Accepted", "Corrected", "Rejected", "Mean change"],
                    [[r["paper_type"].capitalize(), r["papers"], f"{r['decisions']:,}",
                      f"{100 * r['accept_rate']:.1f}\\%", f"{100 * r['correct_rate']:.1f}\\%",
                      f"{100 * r['reject_rate']:.1f}\\%", fmt(r["mean_masi_change"])] for r in rows],
                    r"Second round of expert review (consolidated review, Claude Opus 5.5 agent, 23--24 November 2026), "
                    r"reported apart from the first round (Table~\ref{tab:proposals_by_type}).",
                    "tab:proposals_round2")
    for r in rows:
        print("round 2", r["paper_type"], r["decisions"], r["papers"], round(r["accept_rate"], 3),
              round(r["correct_rate"], 3), round(r["reject_rate"], 3), "redecided", r["redecided_cells"],
              "burst", r["burst_decisions"])


if __name__ == "__main__":
    main()
