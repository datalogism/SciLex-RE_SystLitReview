"""First version vs. revised release: corpus flow and stability of the annotations.

1. Corpus flow: papers of the first version (corpus_v1.bib) kept in, or absent from, the
   2026-11-18 release (corpus_release.bib), and papers new in the release. Papers are
   matched by DOI, else by normalised title.
2. Annotation stability on the papers present in both: the V6 codes of the first version are
   translated into V7 codes with the value-level rules of grid_mapping_v6_v7.csv (renamed
   dimensions and values, merged synonyms, bins 10^k -> 1ek); values whose rule says
   're-check' are left out. For each V7 dimension coded in both versions, we report the share
   of cells left unchanged and Krippendorff's alpha (MASI) between the two versions. A low
   value means that the revision changed the codes (corrections or finer distinctions), not
   only their names.

Outputs: corpus_flow.csv, v1_vs_release_by_dim.csv, tab_corpus_flow.tex, tab_v1_vs_release.tex
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from agreement import alpha, masi, norm
from common import DATA, fmt, live_corpus, read_csv, tex_escape, use_release, write_csv, write_tex_table

TYPES = {"Model or Method": "models", "Dataset": "datasets", "Benchmark": "benchmarks",
         "Review or State of the art": "surveys"}
SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹°", "01234567890")
MIN_CELLS = 10


def entries(path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"@\w+\{([^,\n]+),(.*?)\n\}\s*(?=@|\Z)", text, flags=re.S):
        body = m.group(2)

        def field(name: str) -> str:
            f = re.search(r"\n\s*" + name + r"\s*=\s*\{(.*?)\},?\s*(?=\n\s*[a-z_]+\s*=|\Z)", body, flags=re.S | re.I)
            return f.group(1) if f else ""
        out.append({"key": m.group(1).strip(), "doi": field("doi").strip().lower(),
                    "title": field("title"), "keywords": field("keywords")})
    return out


def clean(s: str) -> str:
    s = s.replace(r"\textasciicircum{}", "^").replace(r"\_", "_").replace("{", "").replace("}", "")
    return s.strip()


def title_key(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", clean(t).lower())


def codes(keywords: str) -> dict[str, set[str]]:
    out = defaultdict(set)
    for kw in re.split(r",\s*", keywords):
        kw = clean(kw)
        if ":" not in kw:
            continue
        dim, value = kw.split(":", 1)
        dim, value = dim.strip().upper(), value.strip()
        if value and value != "?" and "-AUTO" not in dim:
            out[dim].add(value)
    return out


def bins(v: str) -> str:
    v = v.translate(SUPERSCRIPT)
    m = re.fullmatch(r"10\^?(\d)", v)
    return f"1e{m.group(1)}" if m else v


def load_mapping():
    exact, wildcard = {}, {}
    for r in read_csv("grid_mapping_v6_v7.csv"):
        od = r["old_dimension"].upper()
        if r["old_value"] == "*":
            wildcard[od] = r["new_dimension"].upper()
        else:
            exact[(od, r["old_value"].casefold())] = (r["new_dimension"].upper(), r["new_value"], r["note"])
    return exact, wildcard


def to_v7(v6: dict[str, set[str]], exact, wildcard) -> dict[str, set[str]]:
    out = defaultdict(set)
    for dim, values in v6.items():
        for v in values:
            rule = exact.get((dim, v.casefold()))
            if rule:
                nd, nv, note = rule
                if nv:
                    out[nd].add(nv)
                elif "re-check" not in note:
                    out[nd].add(v)
            elif dim in wildcard:
                out[wildcard[dim]].add(v)
            # dimensions without any rule were dropped from the grid
    return out


def main() -> None:
    v1 = entries(DATA / "corpus_v1.bib")
    if use_release():
        rel = entries(DATA / "corpus_release.bib")
    else:  # the corpus of the article (snapshot), with its tags as keywords
        rel = [{"key": r["zotero_key"], "doi": r["DOI"].strip().lower(), "title": r["title"],
                "keywords": ", ".join(t.replace(",", " ") for t in r["tags"].split(";") if t)}
               for r in live_corpus()]
    grid_dims = {r["tag"] for r in read_csv("grid_v7.csv")}
    n_codes = lambda e: len(codes(e["keywords"]).keys() & grid_dims)
    # the release may hold several copies of one paper (e.g. a preprint without codes next to
    # the annotated published version): group them by DOI / title and prefer the annotated one
    index = defaultdict(list)
    for e in rel:
        if e["doi"]:
            index["doi:" + e["doi"]].append(e)
        index["title:" + title_key(e["title"])].append(e)
    title_groups = defaultdict(list)
    for e in rel:
        title_groups[title_key(e["title"])].append(e)
    duplicates = sum(len(g) - 1 for g in title_groups.values() if len(g) > 1)
    pairs, missing = [], []
    for e in v1:
        cands = (index.get("doi:" + e["doi"], []) if e["doi"] else []) + index.get("title:" + title_key(e["title"]), [])
        cands += [c for x in list(cands) for c in title_groups[title_key(x["title"])]]
        r = max(cands, key=n_codes) if cands else None
        (pairs.append((e, r)) if r else missing.append(e))
    matched = {id(r) for _, r in pairs}
    copies = {id(c) for _, r in pairs for c in title_groups[title_key(r["title"])]}
    new = [e for e in rel if id(e) not in copies]
    annotated_new = [e for e in new if codes(e["keywords"])]

    def ptype(e):
        t = [TYPES.get(v) for v in codes(e["keywords"]).get("PAPER_TYPE", [])]
        return "/".join(sorted({x for x in t if x})) or "untyped"

    flow = [{"set": "first version (V1)", "papers": len(v1)},
            {"set": "V1 entries found in the release", "papers": len(pairs)},
            {"set": "  distinct papers", "papers": len(matched)},
            {"set": "V1 papers not in the release", "papers": len(missing)},
            {"set": "papers new in the release", "papers": len(new)},
            {"set": "  of which carry expert codes", "papers": len(annotated_new)},
            {"set": "release (V2)", "papers": len(rel)},
            {"set": "  of which duplicate copies (same title)", "papers": duplicates}]
    write_csv("corpus_flow.csv", flow)
    write_csv("v1_not_in_release.csv", [{"key": e["key"], "doi": e["doi"], "title": clean(e["title"])} for e in missing])
    print(flow)
    print("new papers by type:", Counter(ptype(e) for e in new))
    write_tex_table("tab_corpus_flow.tex", ["Papers", "Count"], [[tex_escape(f["set"]), f["papers"]] for f in flow],
                    r"From the first version to the revised release (papers matched by DOI or title).",
                    "tab:corpus_flow", align="lr")

    exact, wildcard = load_mapping()
    units, changed = defaultdict(list), Counter()
    added, dropped = Counter(), Counter()
    status = Counter()
    lost = []
    per_paper = []
    # one V1 entry per release paper (a paper annotated twice in V1, e.g. as model and dataset,
    # is kept once, with its richer entry)
    best = {}
    for e, r in pairs:
        if id(r) not in best or len(codes(e["keywords"])) > len(codes(best[id(r)][0]["keywords"])):
            best[id(r)] = (e, r)
    for e, r in best.values():
        old = to_v7(codes(e["keywords"]), exact, wildcard)
        newc = codes(r["keywords"])
        p_added = p_changed = 0
        for dim in (set(old) | set(newc)) & grid_dims:
            a = norm(bins(v) for v in old.get(dim, ()))
            b = norm(bins(v) for v in newc.get(dim, ()))
            if a and b:
                units[dim].append([a, b])
                changed[dim] += a != b
                p_changed += a != b
            elif b:
                added[dim] += 1
                p_added += 1
            elif a:
                dropped[dim] += 1
        if not newc.keys() & grid_dims:
            status["kept, no V7 code"] += 1
            st = "kept, no V7 code"
            lost.append({"release_key": r["key"], "doi": r["doi"], "title": clean(r["title"]),
                         "v1_dimensions_coded": len(codes(e["keywords"]))})
        elif p_changed and p_added:
            status["kept, enriched and corrected"] += 1
            st = "kept, enriched and corrected"
        elif p_added:
            status["kept, enriched (new dimensions coded)"] += 1
            st = "kept, enriched"
        elif p_changed:
            status["kept, corrected (codes changed)"] += 1
            st = "kept, corrected"
        else:
            status["kept, codes unchanged"] += 1
            st = "kept, unchanged"
        per_paper.append({"release_key": r["key"], "types": ptype(r) if ptype(r) != "untyped" else ptype(e) + " (V1 type)",
                          "status": st})
    for e in new:
        per_paper.append({"release_key": e["key"], "types": ptype(e),
                          "status": "new, expert codes" if e in annotated_new else "new, enrichment tags only"})
    write_csv("paper_status_by_paper.csv", per_paper)
    write_csv("v1_papers_without_codes_in_release.csv", lost)
    status["new, with expert codes"] = len(annotated_new)
    status["new, enrichment tags only"] = len(new) - len(annotated_new)
    write_csv("paper_status.csv", [{"status": k, "papers": v} for k, v in status.items()])
    print("paper status:", dict(status))
    write_tex_table("tab_paper_status.tex", ["Papers", "Count"],
                    [[tex_escape(k), v] for k, v in status.items()],
                    r"What happened to each paper between the first version and the revised release. "
                    r"Enriched: at least one V7 dimension coded that had no code in the first version; "
                    r"corrected: at least one code changed after translating V6 codes into V7.",
                    "tab:paper_status", align="lr")
    rows, tex = [], []
    for dim, us in sorted(units.items(), key=lambda kv: -len(kv[1])):
        n = len(us)
        a = alpha(us)
        rows.append({"dimension": dim, "cells_in_both": n, "unchanged": round(1 - changed[dim] / n, 3),
                     "mean_masi_change": round(sum(masi(x, y) for x, y in us) / n, 3),
                     "alpha_v1_vs_release": round(a, 3), "coded_only_in_release": added[dim],
                     "coded_only_in_v1": dropped[dim]})
        if n >= MIN_CELLS:
            tex.append([r"\texttt{" + tex_escape(dim) + "}", n, f"{100 * (1 - changed[dim] / n):.0f}\\%",
                        fmt(a), added[dim]])
    write_csv("v1_vs_release_by_dim.csv", rows)
    all_units = [u for us in units.values() for u in us]
    total_changed = sum(changed.values())
    print(f"{len(all_units)} cells coded in both versions; unchanged {1 - total_changed / len(all_units):.3f}")
    write_tex_table("tab_v1_vs_release.tex",
                    ["V7 dimension", "Cells", "Unchanged", r"$\alpha$ V1--V2", "New codes"],
                    tex,
                    r"Stability of the annotations between the first version (V6 codes translated to V7) "
                    r"and the revised release, on the " + str(len(pairs)) + r" papers present in both "
                    r"(dimensions with at least " + str(MIN_CELLS) + r" cells coded in both). New codes: "
                    r"cells coded only in the release.",
                    "tab:v1_vs_release", size=r"\scriptsize")


if __name__ == "__main__":
    main()
