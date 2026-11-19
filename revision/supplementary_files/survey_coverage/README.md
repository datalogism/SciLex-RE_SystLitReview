# Survey coverage — supplementary scripts

How much of the literature included in this review is covered by the surveys of the corpus
(Section "Survey Coverage and Methodological Gaps", Table `tab:survey_coverage`).
Python 3.10+, standard library only.

```bash
python 01_coverage.py      # from the frozen inputs in data/
```

`00_freeze_inputs.py` is how the authors built `data/` (reads the Zotero group of the review
live, the SciLEx citation cache of the review folder `Survey2026`, Semantic Scholar and
OpenAlex); readers do not need it. No API key is stored in `data/`.

## Inputs (`data/`, SHA-256 in `MANIFEST.json`)

| File | Content |
|---|---|
| `corpus.csv` | Papers of the review: Zotero key, DOI, title, year, contribution types, survey codes |
| `survey_refs.json` | Reference DOIs of each survey, with their source (SciLEx cache, Semantic Scholar or OpenAlex) and the announced reference count |
| `s2_ids.json` | Semantic Scholar ids, arXiv ids and titles of every DOI involved, used to match preprints and published versions |

## Measures (`01_coverage.py`)

- **Surveys compared**: 27 papers of the corpus coded as surveys (list and exclusions at the top of the script).
- **Refs / in corpus**: references retrieved with a DOI; those that are papers of this review.
- **Recall**: share of the papers of this review published up to the survey's year (other than the survey itself) that the survey cites; also for dataset papers, model papers, and papers since 2019.
- **Union**: papers of the review cited by no survey (`corpus_uncited.csv`); papers since 2019 cited by at least 3 surveys but absent from the review (`cited_not_in_corpus.csv`).

## What the surveys cover (`02_survey_dimensions.py`)

`python 02_survey_dimensions.py` builds Table `tab:survey_dimensions` (`outputs/tab_survey_dimensions.tex`,
summary in `outputs/survey_dimensions.json`) from the V7 codes of the 27 surveys in the release export
(`../papers-all-20261118-112826.bib`): survey type, SLR methodology, period covered, tasks, Semantic Web
coverage, dataset-model interaction, and cost / code availability / evaluation critique / LLM extraction.

Five surveys added last had no V7 codes in the release. Their codes were read from their full text and are
stored in `data/proposed_codes.json` (source and notes per survey). They are **pending validation by the
expert**, and the table marks these rows with `*`. Once validated, add the tags in Zotero, refreeze the inputs
and delete the entries from that file.

## Known limits

- Only references with a DOI (or arXiv id) can be matched: a median of 78% of the announced references per survey.
- Papers of the review without a DOI (19 Zotero records) cannot be matched.
- Two surveys (10.1145/3674501, 10.1177/22104968251398355) were added to the Zotero group on 2026-11-18 for this comparison (tag `ADDED_BY:survey-coverage-2026-11-18`); their survey dimensions are still to be coded.
