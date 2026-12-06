# Annotation metrics — supplementary scripts

Scripts behind the annotation figures of Sections 3.3 and 3.4 of *A systematic review of
relation extraction since the emergence of Transformers* (revised version). The analyses need
**Python 3.10+, standard library** only; the figures need matplotlib.

Contribution types: surveys, datasets, models and **benchmarks** (a type of its own in the
revised review). The V7 grid has no benchmark column: a benchmark paper is coded on every
dimension that applies to dataset or model papers.

```bash
python run_all.py          # checks data/MANIFEST.json, runs 01–07, writes outputs/
pip install -r requirements.txt
python 09_article_figures.py   # the 3 figures of the article (matplotlib)
python 08_figures.py           # optional: detailed per-dimension figures
python 10_corpus_overview.py    # Section 3.5: statistics (stdlib) and the 4 overview figures (matplotlib)
```

`00_freeze_inputs.py` is how the authors built `data/` from the SciLEx review folders; readers
do not need it.

## Inputs (`data/`, SHA-256 in `MANIFEST.json`)

| File | Content |
|---|---|
| `v6_agreement.csv` | Krippendorff's α (MASI) per dimension of the first version's cross-annotation study (V6 grid, 3 annotators per paper) |
| `grid_v7.csv` | The V7 annotation grid (64 dimensions) |
| `grid_mapping_v6_v7.csv` | Value-level rules translating V6 codes into V7 codes |
| `gold_v1.csv`, `gold_v1_papers.csv` | Human codes of 97 papers exported on 2026-11-14, before nearly all LLM proposals |
| `model_answers.jsonl` | Answers of GLiNER2, DeepSeek V4.1 Flash and Claude Haiku 5.5 on those papers (SciLEx Annotator, `experiments/gold_eval`); rationales and evidence quotes removed |
| `expert_decisions.jsonl` | Every model proposal shown in SciLEx and the expert's decision (accepted / corrected / rejected) |
| `release_metadata.csv` | Bibliographic metadata of the release (year, venue type, rights, DOI, Crossref / OpenCitations citation data, PapersWithCode / LPWC, code) |
| `release_tags.csv`, `corpus_release.bib` | Tags of the 385 papers of the 2026-11-18 release |
| `corpus_v1.bib` | Zotero export of the first version (210 entries, V6 codes) |

No PDF, full text or API key is included.

## Scripts and outputs (`outputs/`)

| Script | Question | Main outputs |
|---|---|---|
| `01_v6_agreement.py` | How reliable was the V6 grid between human annotators? | `tab_v6_agreement.tex` |
| `02_model_vs_expert.py` | How well do annotation models agree with the expert, independently of any proposal? Which dimensions are hard for every model? | `tab_model_vs_expert.tex`, `tab_alpha_by_dim.tex` |
| `03_expert_review_of_proposals.py` | How much did the expert accept / correct the proposals, per model and dimension? | `tab_proposals_by_model.tex`, `tab_proposals_by_dim.tex`, `proposals_by_mode.csv` |
| `04_coverage.py` | How complete is the released annotation? | `tab_coverage.tex` |
| `05_v6_to_v7.py` | Did the V6 dimensions with low agreement become easier to code in V7? | `tab_v6_to_v7.tex` |
| `06_audit_sample.py` | Reproducible audit sample for a second annotator (`--score` to evaluate it) | `audit_sample.csv` |
| `09_article_figures.py` | The three figures of the article: extension of the first version, validation of the LLM-assisted annotation, agreement per dimension | `figures/fig_extension`, `figures/fig_llm_validation`, `figures/fig_alpha_by_dimension` |
| `12_sensitivity.py` | Sensitivity of the main findings to the selection thresholds (reviewer comment MET4): citation-threshold sweep and strict (IF1–IF5) vs. light (C8–C9) selection | `sensitivity.csv`, `figures/fig_sensitivity` |
| `11_window_bias.py` | Effect of the publication window (reviewer comment MET3): surveys per year, survey coverage periods, recent datasets mentioned by surveys | `window_bias.csv` |
| `10_corpus_overview.py` | Section 3.5: publication year, venue type, referencing and accessibility of the 385 released papers, per contribution type, first version vs. added | `corpus_overview.csv`, `figures/fig_overview_<type>` |
| `08_figures.py` | Bar charts per dimension in the style of the first version's agreement figures (sorted, red-to-green, 0.67 / 0.80 thresholds) | `figures/*.png`, `figures/*.pdf` |
| `07_v1_vs_release.py` | What changed between the first version and the release, per paper and per dimension? | `tab_paper_status.tex`, `tab_corpus_flow.tex`, `tab_v1_vs_release.tex`, `v1_papers_without_codes_in_release.csv` |

## Measures

- **Krippendorff's α with MASI distance** (`agreement.py`): set-valued codes, any number of
  coders per unit; 1 = perfect agreement, 0 = chance level, < 0 = systematic disagreement.
  Readings follow Krippendorff (2004): ≥ .800 reliable, .667–.800 tentative.
  When several dimensions are pooled, expected disagreement is computed **within** each
  dimension (values of different dimensions are never paired). This is stricter than
  pooling all values together, which inflates α.
- **Exact / precision / recall / F1**: per cell, value set of the model vs. the expert's.
- **95% confidence intervals**: percentile bootstrap, 1,000 resamples of papers.

## Known limits

- `02` uses the 2026-11-14 export because later human codes often started from a model
  proposal; scoring a model on them would partly score it against its own answers. The 17
  cells of that export whose code came from a proposal are removed.
- `03` measures the usefulness of the proposals, not an independent agreement: the expert
  saw each proposal before deciding. Decisions recorded in bursts of more than 60 per
  minute come from bulk operations (Zotero sync, bulk accept); `proposals_by_mode.csv`
  reports them separately.
- `07`: the release codes of first-version papers were produced by migrating their V6 codes
  with the same mapping, so "unchanged" partly reflects that migration; changed cells are
  actual corrections.

## Added on 2026-11-21

| Script | Question | Main outputs |
|---|---|---|
| `13_lpwc_reference.py` | Do the expert codes agree with an independent reference (Linked Papers With Code: tasks, methods, evaluation datasets, code)? `--fetch` re-queries the LPWC SPARQL endpoint | `lpwc_vs_expert.csv`, `lpwc_vs_expert_by_origin.csv`, `lpwc_disagreements.csv` (to adjudicate), `tab_lpwc_vs_expert.tex` |
| `14_v6_agreement_figures.py` | V6 cross-annotation agreement per dimension, in the article's style | `figures/fig_v6_agreement_<type>.pdf` |
| `15_claude_agent_vs_expert.py` | How well does Claude Opus 5.5, run as an annotation agent without the expert's codes, agree with the expert on 12 validated papers (3 per type)? Split by origin of the expert code (from scratch / accepted or corrected DeepSeek-GLiNER2 proposal) and by the model's stated confidence | `claude_agent_vs_expert.csv`, `tab_claude_agent_vs_expert.tex` |
| `16_llm_by_origin.py` | How did the proposals serve the annotation of the new papers vs the completion of the first-version papers (outcomes per origin and model, share on new V7 dimensions, share decided in bulk)? Needs `07_v1_vs_release.py` first | `llm_by_origin.csv`, `llm_joint_proposals.csv`, `tab_llm_by_origin.tex` |
| `17_confidence_and_evidence.py` | Do the confidence level and the evidence quotes of a proposal tell the expert where to look? Profile of each model's answers (full text, confidence, quotes found) and correction rate per confidence level and evidence status | `model_answer_profile.csv`, `correction_by_confidence.csv`, `tab_model_profile.tex`, `tab_correction_by_confidence.tex` |

**Tag correction.** `../correct_tags.py` must be run before the analyses: it removes the PapersWithCode / LPWC
enrichment tags that SciLEx had written next to the expert codes (e.g. `PTM:T5` for KnowGL, which uses BART),
and restores the first-version codes lost by 41 papers. It rewrites `data/release_tags.csv` and
`../00_corpus/papers.csv` (originals kept as `*.before_correction.csv`) and logs every change in
`../correction_log.csv`. `../push_corrections_to_scilex.py` applies the same changes to the SciLEx review.
All figures use `../figstyle.py`.
