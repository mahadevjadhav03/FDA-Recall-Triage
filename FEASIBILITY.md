# FDA Recall Triage — Feasibility Note

**Status:** Gate 0 PASSED (core project: GO; Supplier Risk extension: conditional GO)
**Last updated:** 2026-10-29

## 1. Project Objective

Build an NLP-based recall triage system that predicts FDA recall classifications (Class I / II / III) from recall descriptions, retrieves similar historical recalls, and reports prediction uncertainty. An optional extension forecasts firm-level recall risk.

## 2. Data Sources

The project uses two openFDA enforcement endpoints:

* Drug Enforcement
* Food Enforcement

Device recalls are excluded from the initial scope because their schema may differ.

## 3. Full Dataset Download

Method: month-wise windows on report_date (no paging needed), raw JSON cached per month, retry with backoff on temporary API errors, deduplication on recall_number. Code: src/fetch.py (download and cache) and src/build_dataset.py (combine and prep).

| Metric | Drug | Food | Total |
| --- | ---: | ---: | ---: |
| API-reported total (checked at sample stage) | 18,043 | 29,505 | 47,548 |
| Downloaded rows | 18,000 | 29,470 | 47,470 |
| Difference | 43 | 35 | 78 |

Rows removed by deduplication on recall_number: 0.

The 78-row gap (0.16%) has a probable cause: the download loop stops before the current month, so the cache covers January 2012 to September 2026 (354 files = 177 months x 2 endpoints) and records reported in October 2026 are not included. This is not yet verified. It can be checked by querying the API for report_date from 2026-10-01 onward (about 43 drug and 35 food records would be expected, possibly slightly more if new weekly reports were added since). The API total may also have changed since the sample-stage check.

Date coverage: data starts in mid-2012 (earliest sample dates: 2012-06-27 for food, 2012-07-04 for drug) and runs through September 2026 (download cutoff). 2012 and 2026 are partial years. History is about 14 years.

Rows per year:

| Year | Drug | Food |
| --- | ---: | ---: |
| 2012 | 434 | 1,917 |
| 2013 | 1,377 | 2,111 |
| 2014 | 1,562 | 2,259 |
| 2015 | 2,020 | 2,834 |
| 2016 | 1,254 | 3,011 |
| 2017 | 1,073 | 3,203 |
| 2018 | 1,426 | 1,958 |
| 2019 | 2,152 | 1,863 |
| 2020 | 1,035 | 1,286 |
| 2021 | 1,016 | 1,181 |
| 2022 | 1,349 | 1,652 |
| 2023 | 1,252 | 2,155 |
| 2024 | 657 | 1,409 |
| 2025 | 765 | 1,617 |
| 2026 (partial) | 628 | 1,014 |

## 4. Data Quality (full data)

* Empty reason_for_recall: 0.00%
* Empty product_description: 0.00%
* Duplicate recall numbers: none
* One food record has classification "Not Yet Classified"; it will be excluded.

## 5. Class Distribution (full data)

| Source | Class I | Class II | Class III |
| --- | ---: | ---: | ---: |
| Drug | 1,750 (9.7%) | 14,534 (80.7%) | 1,716 (9.5%) |
| Food | 12,968 (44.0%) | 14,739 (50.0%) | 1,762 (6.0%) |
| Total | 14,718 (31.0%) | 29,273 (61.7%) | 3,478 (7.3%) |

Observations:

* Class I is rare in drug records (9.7%) but common in food records (44.0%). Product type alone is therefore a strong predictor. A product-type-only baseline is required, and metrics must also be reported per product type.
* Class III is the rarest class overall (7.3%).
* The class mix changes noticeably by year. Drug Class I share ranges from 4.4% (2012) to 23.7% (2019). Food Class I share ranges from 31.6% (2018) to 59.1% (2015). A single test year will therefore be noisy.
* The sample-stage class proportions (first 300 records per endpoint) turned out to be close to the full-data proportions. The sample-stage firm statistics, however, were not informative (the samples cover only about 1-1.7% of the data).

## 6. Duplicates and Event Clustering

* 81.2% of rows share their reason text (case- and whitespace-normalized) with at least one other row.
* There are 12,593 unique event_ids; 82.4% of rows belong to events with more than one row.
* Event size: median 1, 75th percentile 2, mean 3.77, maximum 470.

Implications:

* The effective number of independent samples is closer to 12.6k events than 47k rows.
* Random splits would leak identical text between train and test.
* A single very large event can distort metrics.

Hypothesis (unverified): very large events may explain some of the year-level class-mix spikes. To be checked by inspecting the 10 largest events.

## 7. India Subset

India records (country contains "India"): 293 rows (0.6% of the data), 57 firms.

| Source | Class I | Class II | Class III |
| --- | ---: | ---: | ---: |
| Drug | 30 | 230 | 22 |
| Food | 5 | 4 | 2 |

Decision: too small for separate modelling. Report only as a short descriptive note.

## 8. Supplier Risk Extension (Branch A) Feasibility

Setup: for each snapshot year Y (2014-2025), the population is firms with at least one recall before 1 January of Y. The label is whether the firm has at least one Class I or II recall during Y (Class I only as a secondary target). Firm names were normalized with basic cleaning (lowercase, punctuation and legal-suffix removal, text after "dba" dropped), giving 6,492 normalized firm names. The name mapping has not been checked manually yet.

| Snapshot year | Firms with history | Positives (I/II) | Positives (I) | Recallers in previous year | Positives among previous-year recallers |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2014 | 1,051 | 126 | 47 | 651 | 104 |
| 2015 | 1,606 | 134 | 53 | 701 | 87 |
| 2016 | 2,099 | 200 | 97 | 648 | 99 |
| 2017 | 2,717 | 234 | 94 | 848 | 134 |
| 2018 | 3,250 | 226 | 65 | 792 | 124 |
| 2019 | 3,731 | 228 | 80 | 741 | 113 |
| 2020 | 4,102 | 207 | 76 | 617 | 91 |
| 2021 | 4,419 | 205 | 69 | 549 | 95 |
| 2022 | 4,761 | 207 | 77 | 573 | 92 |
| 2023 | 5,083 | 205 | 75 | 550 | 89 |
| 2024 | 5,439 | 219 | 79 | 598 | 95 |
| 2025 | 5,781 | 251 | 79 | 583 | 108 |

Totals:

* 44,039 firm-year rows
* Positives: 2,442 for Class I/II (5.5% base rate), 891 for Class I only (2.0%)
* Firms with recalls in at least 3 distinct years: 621 of 6,492; at least 5 distinct years: 196

Persistence baseline: the share of firm-years with a Class I/II recall is 15.7% when the firm had a recall in the previous year, versus a 5.5% base rate (about 2.8x). Flagging previous-year recallers marks about 17.8% of firm-years and captures about half of all positives (1,231 of 2,442).

Caveats:

* Only firms that have had at least one recall appear in the data (selection bias). The model estimates repeat-recall risk, not general supplier risk.
* Features should count distinct events, not rows.
* Dormant firms inflate the population; an active-firm restriction should be evaluated.

Decision: conditional GO. The heuristic thresholds set for this project (at least 1,000 firm-year rows and at least 200 positives) are met; they are project heuristics, not established standards. The final decision is made at Gate 3: the model must beat the persistence rule (at the same flag rate, or on PR-AUC / lift@10%) with bootstrap confidence intervals across the 2022-2025 snapshots.

## 9. Risks and Mitigations

| Risk | Evidence | Mitigation |
| --- | --- | --- |
| Train/test leakage through identical text | 81.2% of rows share reason text | Event-grouped temporal split; additional strict evaluation with no shared normalized text across train and test |
| Metrics distorted by very large events | Maximum event size 470 | Sample weights (1/event size) or event cap; event-level metrics |
| Product-type shortcut | Class I share 9.7% (drug) vs 44.0% (food) | Product-type-only baseline; per-product-type metrics |
| Temporal drift | Class I share varies strongly by year | Rolling-origin evaluation; per-year metrics; rolling recalibration |
| Leakage columns | status, termination_date, and likely center_classification_date are filled after classification | Exclude; use only fields available at report time |
| India subset too small | 293 rows | Descriptive note only |
| Supplier-risk selection bias | Only firms with a recall appear | State limitation; claims limited to repeat-recall risk |
| Unreliable downloads | One HTTP 500 during download | Retry with backoff; resumable cache |
| Unexplained row gap | 78 rows (probably October 2026 records not downloaded) | Verify against the October 2026 API count |

## 10. Gate 0 Decision

* **Core Recall Triage: GO.** About 47k records with usable text and labels, all three classes present in sufficient numbers, no empty text fields.
* **Supplier Risk extension: conditional GO** (see Section 8).
* **India analysis:** descriptive only.
* **Evaluation design:** temporal + event-grouped splits with rolling-origin evaluation; a strict no-shared-text evaluation reported alongside the realistic one; a product-type-only baseline; per-product-type and per-class metrics (including Class III).

Note: GO means the data supports the project; it does not predict model performance, which is only known after modelling.

## 11. Outstanding Checks (Phase 1-2)

* Verify the 78-row gap against the October 2026 API count (see Section 3).
* Remove the "Not Yet Classified" row.
* Inspect the 10 largest events (year, class, firm, text).
* Count distinct normalized reason texts and measure label purity of identical texts.
* Check the firm-name mapping manually for the top firms; evaluate an active-firm restriction.
* Save a full missing-value report for all columns and the per-year counts.

## 12. Phase Status

* Phase 0 (feasibility): complete.
* Phase 1 (data pipeline): data downloaded and cached; code split into src/fetch.py and src/build_dataset.py. Remaining: remove the Not Yet Classified row, full missing-value check, October gap check.
* Phase 2 (EDA, splits, metrics): next.

## 13. Reproducibility Notes

* Code: src/fetch.py (resumable; cache in data/raw/full), src/build_dataset.py, and notebooks/02_data_quality_eda.ipynb (reports). Combined dataset: data/processed/enforcement_combined.csv.
* Numbers in this note come from the script run of 2026-10-25 and have not been cross-checked against the openFDA website.
* If ML libraries fail to install on the current Python version (3.14 was observed), use a 3.11 or 3.12 virtual environment.