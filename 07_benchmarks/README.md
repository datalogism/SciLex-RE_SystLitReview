# Benchmark saturation (Section 7.3)

Revision of the saturation analysis (reviewers R1 [CLM5, ADD2, ANA9], R2 [CLM5, INC5, MIS3]).

## 1. Cleaning (`01_clean_benchmarks.py`)

```bash
python -I 01_clean_benchmarks.py     # standard library only
```

- Input: `data/Benchmark_consolidated.csv`, the file of the first version, which is not modified. Its scores are third-party results from PapersWithCode, Nayak et al. 2021 and Ye et al. 2022.
- Outputs:
  - `outputs/benchmark_clean.csv`: one row per configuration and model, with a status (`kept`, `verified`, `corrected`, `unverified`, `dropped`, or `not assessed`).
  - `outputs/cleaning_log.csv`: every change, with its reason.
  - `outputs/configurations.csv`: the evaluation configurations and their test-set sizes.

Scores are compared only within an **evaluation configuration**, made of a dataset, version, setting, metric and matching criterion. The raw file mixes these configurations, so the script reassigns its rows:

- **NYT.** The rows labelled `NYT10-HRL` hold results on the NYT corpus of Zeng et al. (2018), called NYT24. They are split into exact and partial (NYT\*) matching. The Nayak rows labelled `NYT11-HRL` are NYT29 (= NYT10-HRL). Only ReRe is actually on NYT11-HRL.
- **WebNLG.** Scores above 0.9 are partial matching (WebNLG\*). The exact-matching rows have no model after 2021.
- **DocRED.** The script separates three settings:
  - human-annotated training data only;
  - with distantly supervised training data (DREEAM, SSAN);
  - end-to-end extraction (JEREX, REBEL).

Every correction is checked against the papers' own tables, as extracted in `SciLex-LmmAnnotator/experiments/results_extraction`. A value whose paper is outside the collection is kept with the status `unverified`.

The doubtful scores and test-set sizes were checked against the primary papers on 2026-11-19.
- 14 scores were corrected. Nine of the raw values appear in no table of their paper, e.g. KnowPrompt 93.0 (the paper reports 90.2) and REBEL on Re-TACRED 94.0 (the paper reports 90.4).
- No `unverified` row remains.

## 2. Saturation index (`02_saturation.py`)

```bash
python -I 02_saturation.py           # after 01; writes outputs/saturation.{csv,json}, outputs/tab_saturation.tex
```

- **Index.** We use the index of Akhtar et al. (ICML 2026), computed on the k = min(5, m) best scores, with alpha = 0.5.
- **Statuses.**
  - `discriminative`: S < 0.3.
  - `watch`: 0.3 ≤ S < 0.7.
  - `saturated` or `stagnant`: S ≥ 0.7. The configuration is `saturated` when C − s1 ≤ 2 SE(s1), and `stagnant` otherwise.
  - `insufficient`: fewer than 4 scores.
- **Ceiling.** The label ceiling is C = 1 everywhere: no test set has a direct estimate of its error rate. The evidence is discussed in the manuscript:
  - NYT-H: 5,202 of 9,955 distantly labelled NYT10 test instances are correct;
  - TACREV: 998 of 2,350 reviewed test labels were changed;
  - Re-DocRED: about 64.6% of the triples are missing from DocRED.
- **Robustness and plateau.** Each status is also computed with k = 3, with alpha = 1, and without the unverified scores. The plateau year uses the sampling error with alpha = 1.
- **Manuscript copy.** `outputs/tab_saturation.tex` is copied to `src/tables/benchmark/` (Table `tab:saturation`, Section 7.3).

## 3. Results extracted from the papers (`04_from_records.py`), used in the manuscript

```bash
python -I 04_from_records.py                     # writes outputs/benchmark_records.csv, records_log.txt, records_check.csv
python -I 02_saturation.py --source records      # outputs/saturation_records.*, tab_saturation_records.tex
<annotation_metrics venv>/python -I 03_figure.py --source records   # outputs/fig_saturation_records.*
```

- **Inputs** (snapshot of 2026-11-19):
  - `data/results_records.jsonl` (sha256 a18c6b2e…) and `data/results_decisions.jsonl`: 28,825 scores read from the tables of 204 papers of the Survey2026 review, imported into SciLEx on 2026-11-18. The labels come from an LLM; the scores are read from the table cells.
  - `data/results_papers.csv`: the year of each paper.
- **Rules.** The script keeps:
  - test scores in the standard supervised setting;
  - one score per paper for its own model;
  - each baseline once, kept only if a second paper (or the verified consolidated file) reports the same value.

  Each filtering step is counted in `outputs/records_log.txt`. The extracted scores agree within 0.15 point with 58 of the 75 verified consolidated scores they share.
- **Paper check.** `data/topk_verification.csv` records the hand check of the 141 best scores of each configuration against the papers: 72 ok, 33 corrected, 15 moved to another configuration, 21 dropped. Each row gives its source and reason.
- **Test sizes.** They were checked in the dataset papers or in the released files; `configurations_records.csv` gives the source of each.
- **Manuscript copies.** `outputs/tab_saturation_records.tex` → `src/tables/benchmark/tab_saturation.tex` (Table 13), and `outputs/fig_saturation_records.pdf` → `src/img/benchmark/fig_saturation.pdf` (Figure 24).

## 4. Additional analyses (in the manuscript: Sections 6.7, 7.1, 7.3, 7.4 and Appendix B)

| Script | Output | Content |
|---|---|---|
| `05_figure_trends.py` | `fig_trends_records` | best score per year, panels grouped by metric family |
| `06_drivers.py` | `drivers.csv`, `drivers_summary.txt`, `fig_drivers` | S vs benchmark properties (Akhtar et al.'s dimensions): age, test size, who labelled the test set, output format, domain, Wikipedia text, number of relation types, adoption |
| `07_trajectory.py` | `trajectory.csv`, `fig_trajectory` | S recomputed year by year, and the spread of the top-5 scores ("variance collapse") |
| `08_llm_vs_others.py` | `llm_vs_others.csv`, `fig_llm_vs_others` | decoder LLMs (fine-tuned / prompted) vs other systems; `data/llm_verified.csv` (checked LLM scores, with a comparability flag) |
| `09_supervision_curves.py` | `fig_supervision` | best checked score vs amount of supervision (zero-shot, K examples per relation, % of the training set); `data/supervision_verified.csv`, checks in `data/supervision_checks.csv` |
| `10_tag_drivers.py` | `tag_reporting_errors.csv`, `tag_frontier.csv`, `tag_drivers_summary.txt` | from the SciLEx tags of the papers (`data/results_papers_tags.csv`, snapshot of 2026-11-19): extraction errors vs reporting quality, and gap to the state of the art at publication vs architecture, PTM, regime, LLM role, input, graph layers |

`data/topk_check_*.csv` and `data/llm_verification_checks.csv` are the paper checks (verdict, source, table) behind `topk_verification.csv` and `llm_verified.csv`.
| `11_figure_tags.py` | `fig_frontier`, `fig_extraction_errors` | figures of `10_tag_drivers.py` |
| `12_micro_macro.py` | `micro_macro_pairs.csv`, `fig_micro_macro` | micro- vs macro-F1 reported for the same result (same table row) |
| `13_ner_re.py` | `ner_re_pairs.csv`, `fig_ner_re` | entity vs relation F1 (same table row), and best result with gold entities vs end-to-end (checked values) |
| `14_size_vs_score.py` | `size_vs_score.csv`, `fig_size_vs_score` | gap to the best score vs number of parameters; `data/system_sizes.csv` (backbone and size of 92 systems read in their papers) |
| `15_cost_vs_score.py` | `cost_vs_score.csv`, `fig_cost_vs_score` | documented compute (`../06_models/outputs/cost_estimates.csv`) vs gap to the best score, 12 systems |

Metric note: some papers (Distill-RE, ODDA) count `no_relation` in their TACRED/TACREV/Re-TACRED micro-F1 (accuracy-like, about
40 points above the standard metric); their scores are excluded from the comparisons and flagged in `data/llm_verified.csv`.

## 0. Cleaning of the system names (`00_clean_records.py`, 2026-12-07)

```bash
python -I 00_clean_records.py           # data/results_records_clean.jsonl, data/system_names.csv, outputs/clean_log.txt,
                                        # outputs/records_rejected.jsonl, outputs/clean_decisions.jsonl
python -I 04_from_records.py --clean    # consolidation on the cleaned records, written to outputs/clean_run/ (comparison run)
<SciLEx venv>/python push_clean_decisions_to_scilex.py [--apply] [--notes]   # decisions into SciLEx, results notes into Zotero
```

- **One record per id**: 575 older versions of a record are dropped (the latest extraction wins, as in SciLEx); 14 exact duplicates
  in the same table are kept once.
- **Own results without a name** (empty, "Ours", "Our model", "Full model", or the title of the paper): 1,117 records of 25 papers (9 of them were flagged as baselines) take the
  name of the paper's model; variants are kept ("Ours (pure)" → "<name> (pure)"). The name is the hand-set one
  (`data/system_names_overrides.csv`: BlueBERT, PA-LSTM, RAG4RE, TANL), else the label of the paper in the review when it is a model name,
  else "<first author> et al. <year>". `data/system_names.csv` lists the name used for each paper, to review.
- **Other results without a name** (empty, "Baseline", "None", "Model"): 130 rows that a person had named in SciLEx (Consolidate step:
  GenRES, ReLiK, GLiREL, REDFM, MapRE, GPT-RE; `data/system_row_names.csv`) take that name; the other 1,262 cannot be attributed to a
  system and are left out (`outputs/records_rejected.jsonl`). Before, they were pooled as one anonymous baseline per configuration.
- Result: 34,166 records from 254 papers. Effect on the consolidated table (1,059 → 1,051 rows): 10 unverified anonymous or duplicate
  baselines removed, 2 unverified ReLiK rows added, 7 systems renamed; no checked score and no top-5 changes. The hand checks
  (`data/topk_verification.csv`) are matched on the name before cleaning.
- **SciLEx and Zotero.** The same changes are written as decisions of the review (`corrected` with the new system name, `rejected`;
  reviewer `script:00_clean_records.py`), so that SciLEx's board, the results notes in Zotero (62 notes rewritten on 2026-12-07; their
  former content is in `outputs/zotero_notes_backup_*.json`) and the explorer (`../08_explorer`) show the same data.
  `data/results_decisions.jsonl` is the export of the review's decisions after this step (32,919 kept, 1,247 corrected, 1,276 rejected).
- Without `--clean`, `04_from_records.py` reads the raw records and reproduces the outputs of 2026-11-24.
