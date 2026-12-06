# SciLEx-RE: a systematic literature review of relation extraction

This repository visualises and documents a survey of relation extraction (RE) carried out with
[SciLEx](https://github.com/datalogism/SciLEx), a tool to collect, screen and annotate scientific
literature.

It is the supplementary material of *A systematic review of relation extraction task since the emergence of
Transformers* (Ringwald, Gandon, Faron, Michel, Abi Akl;
[arXiv:2511.03610](https://arxiv.org/abs/2511.03610)) and of its revised version.

The review covers surveys, datasets, models and benchmarks for RE. The papers were collected,
screened and annotated with SciLEx, on an annotation grid of 64 dimensions (task, domain, language, backbone, training regime,
evaluation setting, cost reporting, and so on). This repository holds the corpus, the annotations,
the scripts behind every table and figure of the article, and an interactive explorer.

## Explore the review online

**[SciLEx RE explorer](https://datalogism.github.io/SciLex-RE_SystLitReview/)**: one page, two views.

- **Citation network.** The 372 papers of the review and the works cited by or citing at least two
  of them. Filter by publication year, paper type or any annotation dimension, search, and click a
  paper to read its notice (abstract, links, annotations, citations within the review).
- **Performances.** The 36,017 scores that 259 papers report in their tables. Pick a dataset to
  see its leaderboard, a model to see every score reported for it, or both.

The annotated papers are also in a public Zotero library:
**[SciLexRE_Survey](https://www.zotero.org/groups/6768790/scilexre_survey/library)** (the notices of
the explorer link to their Zotero item).

The page is a single self-contained file ([`08_explorer/explorer.html`](08_explorer/explorer.html)):
it also opens locally, without a web server. The scores are read automatically from the papers'
tables and labelled by an LLM: use the leaderboards as a way into the papers, not as verified
rankings. The checked comparisons are those of the article (`07_benchmarks`).

## The corpus at a glance

| | |
|---|---|
| Papers in the revised review | 380 Zotero items, 372 papers in the citation network |
| By contribution type (a paper can have several) | 231 models or methods, 93 datasets, 50 surveys, 37 benchmarks |
| First version | 210 entries (197 distinct papers), all kept in the revision |
| Annotation grid | V7, 64 dimensions ([guidelines](doc/Annotation%20Guidelines%20V7.pdf)) |
| Citation network | 25,734 works and 47,514 citations around the review papers; 1,383 citations between them |

## What is in the repository

Each numbered folder matches a part of the article and has its own README or script headers with
the exact commands. The analyses need Python 3.10+ and the standard library only; the figures need
matplotlib, and the citation network needs networkx and scipy.

| Folder | Content | Article |
|---|---|---|
| [`00_corpus`](00_corpus) | The papers of the review: BibTeX export from SciLEx (`corpus.bib`) and the table every analysis starts from (`papers.csv`) | |
| [`03_annotation`](03_annotation) | Reliability of the annotation: agreement between annotators, LLM proposals against the expert's decisions, coverage of the grid, first version against the revision | Sections 3.3 to 3.5 |
| [`04_citation_network`](04_citation_network) | Citation network of the review: inputs, build scripts, statistics and interactive views | Section 4.1 |
| [`04_survey_coverage`](04_survey_coverage) | How much of the reviewed literature the existing surveys cover, and on which dimensions | Survey coverage and methodological gaps |
| [`05_datasets`](05_datasets) | Dataset papers: domains, tasks, scale, adoption, family trees | Section 5 |
| [`06_models`](06_models) | Model papers: architectures, training regimes, evaluation metrics, compute and API costs | Section 6 |
| [`07_benchmarks`](07_benchmarks) | Scores reported by the papers, benchmark saturation, state of the art, and what drives the scores | Section 7 |
| [`08_explorer`](08_explorer) | The explorer page and the script that builds it | |
| [`data`](data), [`doc`](doc) | Data and annotation guidelines of the first version (V6 grid), and the V7 guidelines | |

Folders with a `data/` subfolder keep their inputs frozen there, with a `MANIFEST.json` recording
their date and SHA-256. The `00_freeze_*.py` scripts are how the authors copied those inputs from
SciLEx; readers start from the frozen files. No PDF, full text or API key is included.

## Reproduce

```bash
git clone https://github.com/datalogism/SciLex-RE_SystLitReview.git
cd SciLex-RE_SystLitReview

python 03_annotation/run_all.py              # annotation tables (standard library)
python 04_survey_coverage/01_coverage.py     # survey coverage
python 05_datasets/01_dataset_analysis.py    # dataset statistics
python 07_benchmarks/04_from_records.py      # evaluation configurations from the reported scores

pip install networkx scipy
python 04_citation_network/rebuild.py        # citation network, then the explorer page
python -I 08_explorer/build_explorer.py      # the explorer page alone
```

A rebuild of the citation network reproduces its nodes, citations and statistics. Paper types,
labels and notices follow the current state of the review, so a few papers differ from the
published build (details in [`04_citation_network/README.md`](04_citation_network/README.md)).

## Earlier version

The citation network of the first version is at https://datalogism.github.io/SciLexRE/, and its
data in [`data`](data).

## Cite

```bibtex
@misc{ringwald2025relationextraction,
  title  = {A systematic review of relation extraction task since the emergence of Transformers},
  author = {Ringwald, Celian and Gandon, Fabien and Faron, Catherine and Michel, Franck and Abi Akl, Hanna},
  year   = {2025},
  doi    = {10.48550/arXiv.2511.03610},
  url    = {https://arxiv.org/abs/2511.03610}
}
```

## License

Code under the [MIT License](LICENSE). The interactive network views reuse the sigma.js template
of the Oxford Internet Institute.
