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

Still to verify by hand:
- the `unverified` rows;
- the test sizes marked `?` in `configurations.csv`.
