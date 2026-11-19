# Revised version of the review (2026)

Supplementary material of the revised version of *A systematic review of relation extraction
since the emergence of Transformers*. The material of the first version is kept unchanged in
`../data` and `../doc`.

## `doc/`

| File | Content |
|---|---|
| `AnnotationGridV7.csv` | The V7 annotation grid (dimensions, values, mapping from V6, reviewer items) |
| `AnnotationGuidelinesV7.md` | The V7 annotation guideline (including the `COST_*` dimensions of Section 6.7) |
| `AnnotationGuidelinesV7.pdf` | The V7 annotation guideline as distributed to annotators (before the `COST_*` dimensions) |

## `supplementary_files/`

Scripts and frozen inputs behind the figures and tables of the article. Each folder has its own
scripts; the analyses need Python 3.10+ (standard library), the figures need matplotlib.

| Folder | Sections | Content |
|---|---|---|
| `annotation_metrics/` | 3.3-3.5 | Agreement (V6 cross-annotation, models vs expert), completeness, V6 to V7, corpus overview, sensitivity to the selection thresholds |
| `citation_network/` | 4.1 | Citation network of the corpus and its one-hop neighbourhood, global structure, interactive view |
| `survey_coverage/` | 4.2 | What the surveys cover, and how much of the corpus they cite |
| `dataset_analysis/` | 5 | Dataset papers: statistics, domain comparison, adoption, family trees |
| `snapshot/` | 5-7 | Frozen snapshot of the SciLEx review (`data/`, SHA-256 in `MANIFEST.json`), model analysis (Section 6), consolidated results (`01_consolidate_results.py`), cost estimates (`04_cost_evidence.py`, `05_cost_estimates.py`, `data/cost_inputs.csv` with source quotes) |
| `benchmark_saturation/` | 7 | Benchmark saturation analysis |

No PDF, full text or API key is included. Paper metadata and abstracts come from the public
Zotero group of the review.
