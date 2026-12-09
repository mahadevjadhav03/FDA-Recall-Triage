# FDA Recall Triage

**NLP severity classification of FDA drug and food recalls** (Class I / II / III), built on public openFDA data.

> **Status: work in progress.** The data pipeline, data audit, EDA, validation design and baseline modelling (Phase 3) are complete. Probability calibration, threshold selection, error analysis and a deployed demo are next. All results below are preliminary.

---

## Problem

When a drug or food product is recalled, the FDA assigns a class: **Class I** (reasonable chance of serious harm or death), **Class II** (temporary or reversible harm) or **Class III** (harm unlikely). Quality and compliance teams need to understand quickly how serious a recall is and which earlier recalls look similar.

This project asks: *can the free-text recall reason predict the FDA's classification, and how do we measure that honestly?*

The second half of the question is the focus. Published work on FDA device recalls reports very high accuracy, but recall data is full of repeated texts and near-identical records from the same recall event. Without careful validation, a model can look excellent simply by memorising text. So this project puts the validation design first.

## Data

- **Source:** [openFDA](https://open.fda.gov/) drug and food enforcement (recall) API.
- **Size:** 47,469 records after cleaning (drug 18,000, food 29,469), report dates June 2012 to September 2026.
- **Collection:** month-wise API windows, retry with backoff, raw JSON cached per month (resumable).
- **Not included in this repository.** `data/` is git-ignored. See *How to reproduce* below.
- **Cutoff:** records reported after September 2026 are not included.

Data is provided by the U.S. FDA through openFDA. This project is not affiliated with or endorsed by the FDA.

## Project status

| Phase | What | Status |
|---|---|---|
| 0 | Feasibility check on samples and full data | Done |
| 1 | Data pipeline and cleaning | Done |
| 2 | EDA, leakage-aware splits, evaluation protocol | Done |
| 3 | Baselines and model experiments (E1 to E6), model selection | Done (gradient boosting skipped as optional) |
| 4 | Calibration, Class I threshold, error analysis | Next |
| 5 | Retrieval of similar past recalls | Planned |
| 6 | Deployment (FastAPI + Streamlit) | Planned |
| 7 | Uncertainty estimates (conformal prediction) | Planned |
| 8 | Optional extensions (firm-level risk forecast, transformer comparison) | Optional |
| 9 | Packaging (final README, plots, write-up) | Planned |

## Key findings from the data audit and EDA

- **Class mix depends on product type.** Class I is 44.0% of food recalls but only 9.7% of drug recalls. Overall: Class I 31.0%, Class II 61.7%, Class III 7.3%.
- **Class mix drifts over time.** Drug Class I share ranges from 4.4% to 23.7% by year; food Class I from 31.6% to 59.1%. A single test year would be noisy, so evaluation uses four rolling folds.
- **Records of one recall event almost always share a class.** Across multi-record events, 98.26% of records match their event's majority class. The largest event has 470 records. Random splits would leak labels.
- **Heavy text repetition.** 81.2% of records share their reason text with at least one other record, and the 47,469 records contain only 12,827 distinct (class, text) descriptions.
- **Same event and same text can still carry different labels.** In the fold 1 training data, 84 event-text pairs have conflicting classes, which puts a ceiling on what any text-only model can achieve.
- **Target leakage columns identified.** `termination_date` is missing almost only for recalls that are still open (3,818 of 3,818 Ongoing, 876 of 880 Completed), so `status`, `termination_date` and `center_classification_date` are excluded from modelling.
- **Data quality fixes:** one record with an impossible date (year 2121) set to missing, and one record with no classification removed from the modelling dataset (the raw data is kept unchanged).
- **Feasibility check for an optional extension:** across 44,039 firm-year observations, a firm with a recall in the previous year had a 15.7% chance of a Class I/II recall versus a 5.5% base rate. Any firm-level model would have to beat this persistence baseline.

## Validation design

Four rolling-origin folds (test year T, calibration year T-1, training years up to T-2). 2026 is a partial year and is not used as a test fold.

| Fold | Test year | Train | Calibration | Test | Strict test | Strict share |
|---|---|---:|---:|---:|---:|---:|
| 1 | 2022 | 32,775 | 2,197 | 3,001 | 2,231 | 74.3% |
| 2 | 2023 | 34,972 | 3,001 | 3,407 | 2,643 | 77.6% |
| 3 | 2024 | 37,973 | 3,407 | 2,066 | 1,352 | 65.4% |
| 4 | 2025 | 41,380 | 2,066 | 2,382 | 1,646 | 69.1% |

- **Two evaluations.** *Realistic* uses all test records. *Strict* uses only test records whose normalised reason text never appears in the training data.
- **Event purge.** Events present in the calibration or test year are removed from training. In this data the purge removed 0 records in every fold, so the temporal split already separates events; the check is kept as a safeguard.
- **Metrics.** Macro-F1 (so the rare Class III counts equally), per-class precision and recall. Accuracy is not used as a headline metric.
- **No model selection on test data.** Keyword rules were derived from fold 1 training data only. Hyperparameters and the final model were chosen with chronological, event-grouped validation inside the fold 1 training years (2017 to 2020). The calibration data was not used in Phase 3.

## Results (preliminary)

Mean over the four external test folds. Std is the sample standard deviation of macro-F1 across folds.

| Model | Macro-F1 realistic | Macro-F1 strict | Class I recall (realistic) | Class III recall (realistic) | Class III precision (realistic) |
|---|---:|---:|---:|---:|---:|
| Majority class / product-type prior (identical) | 0.2481 | 0.2480 | 0.0000 | 0.0000 | 0.0000 |
| Keyword rules (6 rules) | 0.5413 | 0.5173 | 0.6174 | 0.0749 | 0.2812 |
| TF-IDF + logistic regression (default) | 0.6225 | 0.6068 | 0.7574 | 0.2462 | 0.4406 |
| + product description text | 0.5944 | 0.5807 | 0.7105 | 0.1971 | 0.4398 |
| + product type and voluntary/mandated | 0.6218 | 0.6069 | 0.7536 | 0.2459 | 0.4305 |
| + event-size sample weights | 0.6456 | 0.6253 | 0.7701 | 0.3342 | 0.4362 |
| **+ balanced class weights (selected)** | **0.6439** | **0.6282** | **0.8239** | **0.5964** | **0.3112** |

Macro-F1 standard deviation across folds is about 0.07 to 0.08 for the TF-IDF models, so differences of 0.002 to 0.02 between them are within noise.

**Model selection.** The sample-weighted model scored marginally higher macro-F1 on the external test folds (0.6456 vs 0.6439), but the difference is far smaller than the fold-to-fold spread. The model was chosen beforehand using inner validation (fold 1 training years 2017 to 2020):

| Model | Macro-F1 | Class I recall | Class III recall |
|---|---:|---:|---:|
| Default | 0.5960 | 0.6905 | 0.2661 |
| **Balanced class weights** | **0.6110** | **0.7320** | **0.6015** |
| Sample weights | 0.6025 | 0.7136 | 0.3221 |

**Selected configuration:** logistic regression, balanced class weights, C = 1.0, TF-IDF word 1-2-grams, min_df = 2, max 50,000 features, trained on the normalised recall reason only.

What the experiments show:

- The product-type prior is identical to the majority class because Class II is the most common class in both drug and food.
- Hyperparameter tuning (12 combinations, 48 evaluations) kept the default settings.
- **Adding product description text made results worse, and adding product type and recall type changed almost nothing**, so the final model uses the recall reason only.
- **Balanced class weights raise Class I recall from 0.757 to 0.824**, the most important number for a severity triage task, and Class III recall from 0.246 to 0.596. The cost is lower precision (Class III precision 0.441 to 0.311) and lower Class II recall (about 0.83 to 0.69).
- **Fold 3 (test year 2024) is the weakest fold for the non-trivial models.**
- The gap between realistic and strict macro-F1 is small (0.6439 vs 0.6282 for the selected model).

## What is next

- Check probability calibration and choose a Class I decision threshold on the reserved calibration data.
- Written error analysis of missed Class I recalls, including why 2024 is hard.
- Deploy a small demo app (FastAPI + Streamlit) that returns a predicted class and similar past recalls.
- Optional: uncertainty estimates (conformal prediction), gradient boosting, a firm-level risk forecast, and a transformer comparison.

## Repository structure

```
FDA-Recall-Triage/
├── README.md
├── FEASIBILITY.md                 # Gate 0 feasibility note
├── notebooks/
│   ├── 01_feasability.ipynb       # sample-level feasibility checks
│   ├── 02_data_quality_eda.ipynb  # column-by-column data audit
│   ├── 03_data_cleaning.ipynb     # cleaning decisions -> recalls_clean.csv
│   ├── 04_eda.ipynb               # target, text, event and firm analysis
│   ├── 05_splits.ipynb            # rolling temporal folds + strict flag
│   └── 06_baseline_models.ipynb   # evaluation harness, baselines, experiments E1-E6
├── src/
│   ├── fetch.py                   # month-wise openFDA download with cache and retry
│   └── build_dataset.py           # combine raw JSON files, basic preparation
├── reports/                       # versioned result tables (fold-level and summary CSVs)
└── data/                          # not tracked (raw JSON cache and processed CSVs)
```

## How to reproduce

Requirements: Python with `requests`, `pandas`, `numpy`, `scikit-learn` and `jupyter`. Developed with Python 3.14 and pandas 3.x. Run everything from the repository root.

1. **Download and combine the raw data** (needs internet; resumable, cached in `data/raw/full`):

   ```python
   from src.build_dataset import load_all, prep

   df = prep(load_all())
   df.drop(columns=["openfda"], errors="ignore").to_csv(
       "data/processed/enforcement_combined.csv", index=False)
   ```

   `load_all()` downloads every month up to the month before the current one. The dataset used here was downloaded in October 2026, so it ends in September 2026. To match it, change the stopping condition in `load_all()` so that months after September 2026 are skipped.

2. **Run the notebooks in order:** `03_data_cleaning` (creates `recalls_clean.csv`), `05_splits` (creates `temporal_splits.csv`), then `06_baseline_models` (writes the tables in `reports/`). Notebooks `01`, `02` and `04` document the audit and EDA and are not required to rebuild the data.

Because recall data keeps being added to openFDA, a fresh download will contain more recent records than the cutoff above.

## Limitations

- Results are preliminary: probabilities are not calibrated yet, the decision threshold has not been tuned, and a single text field is used.
- Label noise caps achievable performance (same event and text with different classes).
- Balanced class weights increase recall for the minority classes at the cost of precision; the precision of Class III predictions is low.
- Differences between the top models are within fold-to-fold variation; four test years are a small sample.
- Firm names were normalised with basic rules and not checked manually; firm is used for analysis, not as a model feature.
- Device recalls are not included (different schema).
- This is an educational project. It must not be used for regulatory, compliance or safety decisions.

## Author

**Mahadev Jadhav**, Pune, India
GitHub: [github.com/mahadevjadhav03](https://github.com/mahadevjadhav03) | LinkedIn: [linkedin.com/in/mahadevjadhav03](https://linkedin.com/in/mahadevjadhav03)
