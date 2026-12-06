# Citation network of the SciLEx RE review (revised release)

Interactive version of the citation network analysed in Section 4.1, built with the sigma.js
template of the Oxford Internet Institute (same template as the first version,
https://datalogism.github.io/SciLexRE/index.html).

- `index.html` opens the **review view** (default), styled after the SciLEx dashboard
  (`css/scilex.css`, `js/scilex_network.js`, `js/d3.min.js` copied from SciLEx): only the 370
  papers of the review and the 1,394 citations between them, d3-force layout (same forces as the
  dashboard). Cross-filters in the sidebar (publication year, access, code, item type and the
  V7 annotation dimensions; OR within a card, AND across cards), clickable legend (click a type
  to hide/show it, double-click to keep only it), search, "keep this paper and its neighbours".
  Clicking a paper opens a read-only notice laid out like the SciLEx Explore notice (types,
  access, links, origin, annotation status, counts, abstract, annotations by dimension, citing
  and cited review papers); clicking an annotation value filters on it; `#<Zotero key>` in the
  URL opens a paper. Notices only show V7 grid dimensions, without screening tags (SCREEN,
  EXCLUSION, INCLUSION_EXCEPTION) and without values still to fill (`?`).
  Data: `data_core.json`, rebuilt by `python core_view.py` from `data.json`, the release export
  `../00_corpus/corpus.bib`, `../03_annotation/data/release_metadata.csv` and
  `grid_v7.csv`.
- `explore.html?config=config.json` opens the **backbone view** (sigma.js): the papers of the
  review and the works linked to at least two of them (`data.json`, `config.json`); the legend
  filters papers there too.
- `explore.html?config=config_full.json` opens the **full network**: the papers of the review, all
  the works they cite and all the works citing them, i.e. their one-hop neighbourhood in both
  directions, as in the first version (`data_full.json`).
- `network_stats.json`: size, density, modularity, communities, diameter of the network.
- `global_structure.json` (`python global_structure.py`): figures of Section 4.1.1 — construction
  effect, citations among review papers, path lengths, clustering vs random graph, Louvain
  stability over seeds, and the type of the most cited review paper in each community.
- `data_v1.json`: the network of the first version, for comparison.

Colours: green models, orange datasets, purple benchmarks, blue surveys, grey cited or citing
works. Review papers without any citation data (e.g. without a DOI) are placed in a grid below the network.

A single-page version, with the performances reported by the papers, is in `../08_explorer`
(`explorer.html`, self-contained: it opens as a local file).

Rebuild (needs networkx and scipy), from the inputs frozen in `data/`:

    python rebuild.py    # build_network, relayout, exclude_papers, relayout, core_view, global_structure, explorer

- `data/review_papers.csv`, `data/citations_cache.json`, `data/citers_cache.json`: the papers of
  the review and their citation links, copied from the SciLEx review by
  `python 00_freeze_inputs.py --review C:/Users/<you>/SciLEx/Survey2026` (authors only;
  `data/MANIFEST.json` records the date and the SHA-256 of the files).
- The steps can also be run one by one; `build_network.py --review <SciLEx review folder>` reads
  the review directly instead of `data/`.
- What a rebuild reproduces: the nodes, the citations, `network_stats.json`,
  `global_structure.json` and the layout of the backbone (`layout.json`). The positions in
  `data_full.json` and `data_core.json` are recomputed. The types, labels and notices follow the
  current state of the review (`data/review_papers.csv`, `../00_corpus/corpus.bib`), so a few
  papers re-typed or re-annotated since the published build come out different.

    python relayout.py   # readable layout, ShortTitle_Year / FirstAuthor_Year labels, corpus citations

`relayout.py` keeps the build output in `data_original.json` and caches the layout in
`layout.json` (pass `--recompute-layout` to redo it, ~7 min). The page lets readers group papers
by type, show only the papers of the review, and size nodes by citations, citations within the
review corpus or PageRank.

The page loads its JSON files over HTTP: open it through a web server (e.g. GitHub Pages, or
`python -m http.server` in this folder), not as a local file.
