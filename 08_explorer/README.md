# SciLEx RE explorer: citation network and reported performances, in one page

`explorer.html` is a single self-contained page (data, styles and scripts inlined, about 3 MB):
it opens as a local file, with no web server and no network access.

    python -I build_explorer.py        # standard library only; rewrites explorer.html

## Views

- **Citation network.** The backbone network of `../04_citation_network/explore.html`: the papers
  of the review and the works cited by or citing at least two of them, with the same layout
  (`data.json`). On top of it, the SciLEx-dashboard filters of `index.html` (publication year,
  access, code, V7 annotation dimensions; OR within a card, AND across cards), the clickable
  legend, the search, and the read-only notice of each paper. "Show cited or citing works" hides
  or shows the works outside the review; clicking one lists the review papers it cites or is
  cited by.
- **Performances.** The board of SciLEx's Analyses tab ("Performances reported by the papers",
  `scilex/gui/components/results_board.py`), on the scores of `../07_benchmarks/data/results_records.jsonl`:
  - pick a **dataset** (left list): its leaderboard for a metric, split and setting, as a chart of
    the 25 best scores and a sortable table, with a CSV download;
  - pick a **model** (left list, "Models"): every score the papers report for it, with its rank
    on each benchmark (dataset × metric × split × setting);
  - pick **both**: the model is highlighted in the leaderboard of the dataset. Each list is
    restricted by the other selection (the datasets a model is scored on, the models scored on a
    dataset).

  The scores are the consolidated ones of `../07_benchmarks` (`00_clean_records.py`): one record per id, the
  papers' own systems called "Ours" or left unnamed carry the name of the paper's model, and the rows that
  cannot be attributed to a system are left out. These changes are decisions of the SciLEx review
  (`results_decisions.jsonl`), so the page, SciLEx and the results notes in Zotero show the same data.

  Same rules as SciLEx: names are grouped whatever their case, spaces and punctuation and shown
  under their most frequent spelling; a row is the best score of a system in a paper; rejected
  records are dropped and the corrections of `results_decisions.jsonl` applied; metrics named as
  errors or losses are ranked ascending.

The two views are linked: a paper of a leaderboard opens its notice in the network; a notice lists
the datasets and the own systems of the paper, which open the board; "Show these papers in the
network" filters the network on the papers reporting the selected scores. The address keeps the
state (`#net/<Zotero key>`, `#perf/<dataset>/<model>`).

## Files

| File | Role |
|---|---|
| `build_explorer.py` | reads the inputs, inlines everything into `explorer.html` |
| `template.html`, `explorer.css`, `explorer.js` | sources of the page (plus `../04_citation_network/css/scilex.css` and `js/d3.min.js`) |
| `explorer.html` | the page (generated: do not edit) |

Inputs: `../04_citation_network/data.json` and `data_core.json` (rebuilt by
`../04_citation_network/rebuild.py`), `../07_benchmarks/data/results_records.jsonl`,
`results_decisions.jsonl` and `results_papers.csv`.

The labels of the scores (system, dataset, metric, split, setting) come from an LLM and the values
from the table cells: a leaderboard is a way into the papers, not a verified ranking. The checked
comparisons of the article are in `../07_benchmarks`.
