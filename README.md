# FDA Recall Triage

**NLP severity classification of FDA drug and food recalls** (Class I / II / III), built on public openFDA data and deployed as a web application.

**Live demo:** [fda-recall-triage.onrender.com](https://fda-recall-triage.onrender.com) (free Render instance: after a period of inactivity it spins down, so the first request can take a while)

## Results at a glance

- **47,469 FDA recalls** collected through the openFDA API (2012 to 2026), audited, cleaned and modelled with a leakage-aware validation design.
- **TF-IDF + logistic regression**, probabilities calibrated with a sigmoid (test log loss 0.699 to 0.628), and a Class I priority flag at a calibrated probability of 0.17.
- On four held-out test years (2022 to 2025) the flag found **96.7% of Class I recalls** at **58.7% precision**, flagging 56% of all recalls.
- Deployed as a **FastAPI + Streamlit** application in a single Docker container on Render.

---

## Problem

When a drug or food product is recalled, the FDA assigns a class: **Class I** (reasonable chance of serious harm or death), **Class II** (temporary or reversible harm) or **Class III** (harm unlikely). Quality and compliance teams need to understand quickly how serious a recall is.

This project asks: *can the free-text recall reason predict the FDA's classification, and how do we measure that honestly?*

The second half of the question is the focus. Published work on FDA device recalls reports very high accuracy, but recall data is full of repeated texts and near-identical records from the same recall event. Without careful validation, a model can look excellent simply by memorising text. So this project puts the validation design first.

## Pipeline

| Stage | What was built | Where |
|---|---|---|
| Data collection | Month-wise openFDA downloader with retry, raw JSON cache and resumable runs | `src/fetch.py`, `src/build_dataset.py` |
| Data audit and cleaning | Column-by-column audit, leakage identification, documented cleaning decisions | `notebooks/02`, `notebooks/03` |
| Exploratory analysis | Target, text, recall-event and firm analysis | `notebooks/04` |
| Validation design | Four rolling temporal folds, event-aware checks, strict evaluation | `notebooks/05` |
| Modelling | Baselines, six model experiments, model selection by inner validation | `notebooks/06` |
| Calibration and threshold | Probability calibration, Class I threshold, error analysis, final test evaluation | `notebooks/07` |
| Deployment | FastAPI backend, Streamlit frontend, Docker, hosted on Render | `src/api`, `src/app`, `Dockerfile` |

## Data

- **Source:** [openFDA](https://open.fda.gov/) drug and food enforcement (recall) API.
- **Size:** 47,469 records after cleaning (drug 18,000, food 29,469), report dates June 2012 to September 2026.
- **Collection:** month-wise API windows, retry with backoff, raw JSON cached per month (resumable).
- **Not included in this repository.** `data/` is git-ignored. See *How to reproduce* below.
- **Cutoff:** records reported after September 2026 are not included.

Data is provided by the U.S. FDA through openFDA. This project is not affiliated with or endorsed by the FDA.

## Key findings from the data audit and EDA

- **Class mix depends on product type.** Class I is 44.0% of food recalls but only 9.7% of drug recalls. Overall: Class I 31.0%, Class II 61.7%, Class III 7.3%.
- **Class mix drifts over time.** Drug Class I share ranges from 4.4% to 23.7% by year; food Class I from 31.6% to 59.1%. A single test year would be noisy, so evaluation uses four rolling folds.
- **Records of one recall event almost always share a class.** Across multi-record events, 98.26% of records match their event's majority class. The largest event has 470 records. Random splits would leak labels.
- **Heavy text repetition.** 81.2% of records share their reason text with at least one other record, and the 47,469 records contain only 12,827 distinct (class, text) descriptions.
- **Same event and same text can still carry different labels.** In the fold 1 training data, 84 event-text pairs have conflicting classes, which puts a ceiling on what any text-only model can achieve.
- **Target leakage columns identified.** `termination_date` is missing almost only for recalls that are still open (3,818 of 3,818 Ongoing, 876 of 880 Completed), so `status`, `termination_date` and `center_classification_date` are excluded from modelling.
- **Data quality fixes:** one record with an impossible date (year 2121) set to missing, and one record with no classification removed from the modelling dataset (the raw data is kept unchanged).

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
- **No model selection on test data.** Keyword rules were derived from fold 1 training data only. Hyperparameters and the final model were chosen with chronological, event-grouped validation inside the fold 1 training years (2017 to 2020). The calibration data was not used for model selection.

## Model comparison

Mean over the four external test folds. Models use default settings unless stated.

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

## Calibration, Class I threshold and final test results

The selected model (balanced logistic regression) was kept frozen. For each fold, the calibration year (T-1) was split into two event-disjoint halves: one fits the probability calibrator, the other compares calibration methods, picks the threshold and is used for error analysis. The test folds were used once, after all decisions were fixed.

- **Calibration:** sigmoid calibration was selected (lowest mean log loss on the validation half; isotonic was worse on average). On the test folds the log loss fell from 0.699 to 0.628.
- **Class I threshold: 0.17.** Rule (an assumption): the lowest threshold at which Class I precision is at least 0.50 in every calibration-validation fold, which gives the highest recall under that constraint.
- **Prediction rule:** predict Class I if the calibrated P(Class I) is at least 0.17; otherwise predict the more probable of Class II and Class III.

Mean over the four test folds (std across folds in brackets):

| Evaluation | Class I recall | Class I precision | Share of records flagged | Macro-F1 (rule) | Macro-F1 (plain model) |
|---|---:|---:|---:|---:|---:|
| Realistic | 0.967 (0.031) | 0.587 (0.090) | 0.561 | 0.555 | 0.644 |
| Strict | 0.956 (0.044) | 0.548 (0.096) | 0.570 | 0.532 | 0.628 |

Fold 3 (test year 2024) is the weakest: Class I precision 0.472 and recall 0.932 (strict: 0.426 and 0.898).

Class I results by product type (test folds pooled):

| Product type | Records | Class I share | Flagged share | Class I precision | Class I recall |
|---|---:|---:|---:|---:|---:|
| Drugs | 4,023 | 7.7% | 14.6% | 0.480 | 0.910 |
| Food | 6,833 | 49.9% | 80.4% | 0.607 | 0.978 |

What this shows:

- Class I recall stayed high on later years (0.967 on the test folds), close to what the calibration data predicted, so the threshold transferred well across years.
- **The single global threshold works very differently by product type.** For drugs it is a real filter: it flags 14.6% of records and finds 91% of Class I recalls. For food, where about half of all recalls are Class I, it flags 80% of records, so precision (0.607) is only slightly above the Class I base rate (0.499). Overall the flag is about 1.7 times more precise than flagging everything, but most of that lift comes from drugs.
- Using the rule costs macro-F1 compared with the plain model (0.555 vs 0.644), because flagging more records as Class I takes records away from Class II and Class III. The rule is meant as a priority flag on top of the class prediction, not as a replacement for it.

### Error analysis (calibration-validation data, threshold 0.17)

- 40 Class I recalls were missed (false negatives) and 1,141 other recalls were flagged as Class I (false positives).
- Each of the top missed Class I texts comes from a single recall event, and their Class I probability is low (about 0.07 to 0.14). Examples are undeclared wheat allergen, temperature abuse and failed dissolution specifications: wording that resembles typical Class II recalls but was classified Class I in those events.
- The most frequent false positives are Listeria and undeclared-allergen texts, also concentrated in single events. Their same-text Class I share is only 0.0 to 0.32, so the FDA classified similar wording differently across events.
- This is label ambiguity: text alone cannot always separate Class I from Class II, which is a limit of a text-only model.

## Deployed application

### Architecture

```mermaid
flowchart LR
  U[User] --> S[Streamlit UI]
  S -->|POST /predict| A[FastAPI]
  A --> M[(Calibrated TF-IDF + logistic regression artifact)]
```

- **Backend (FastAPI, `src/api/main.py`):** loads the saved model artifact at startup, validates the input, and returns the class, calibrated probabilities and a Class I priority flag.
- **Frontend (Streamlit, `src/app/app.py`):** text box, example inputs, a priority banner, the predicted class, the Class I probability, calibrated class probabilities, a short model description, and readable messages for invalid input.
- **Single container:** both services run in one Docker container. FastAPI listens on `127.0.0.1:8000` inside the container and is not exposed; Streamlit listens on the port given by the `PORT` environment variable (default 10000). This keeps the free hosting setup simple; a production system would run them as separate services.
- **Hosting:** Docker web service on Render (free instance).

### The model artifact

`models/deployment/fda_triage_fold4_v1.joblib` (about 2.2 MB) contains the calibrated classifier, the Class I threshold (0.17), the class names and the calibration method. It is the **fold 4** model: trained on recalls reported up to 2023, with the sigmoid calibrator fitted on half of the 2024 calibration year. Its own held-out test year (2025) gave Class I recall 0.987, precision 0.575 and 59% of records flagged. The artifact is created by `07_calibration_thresholds.ipynb` (saved to `models/`) and copied to `models/deployment/`.

### Decision rule

1. If the calibrated probability of Class I is at least 0.17, predict **Class I** and raise the priority flag.
2. Otherwise predict the more probable of Class II and Class III.

This differs on purpose from picking the class with the highest probability, because the threshold was tuned for Class I recall.

### Input checks

- Text must be 5 to 2000 characters.
- If none of the words in the text appears in the model's vocabulary (for example random characters), the API returns **422** and makes no prediction. Without this check such text produces a fixed, meaningless output (a Class I probability of 0.189, which would be flagged at the 0.17 threshold).
- This check is a vocabulary check, not a check that the text is a real recall reason: ordinary English sentences made of common words still reach the model.

### API

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Service message |
| `/health` | GET | Status, calibration method and the Class I threshold |
| `/predict` | POST | Classify a recall reason |

Request body:

```json
{"reason": "Product contains undeclared peanut allergen"}
```

Response fields of `/predict`:

| Field | Meaning |
|---|---|
| `predicted_class` | Class from the decision rule above |
| `class_probabilities` | Calibrated probability of each class |
| `class_i_probability` | Calibrated probability of Class I |
| `class_i_priority_flag` | `true` if the Class I probability is at least the threshold |
| `threshold` | Class I threshold used (0.17) |
| `known_terms` | Number of model vocabulary terms found in the text |

Errors: **422** for text outside the length limits or with no recognised words (the message is `The text contains no words the model recognizes from FDA recall descriptions, so no prediction was made.`), and **500** if the prediction fails. When running locally, interactive documentation is available at `http://127.0.0.1:8000/docs`.

### Run it locally

```bash
pip install -r requirements-deploy.txt

# terminal 1: API
python -m uvicorn src.api.main:app --reload

# terminal 2: Streamlit UI
python -m streamlit run src/app/app.py
```

The UI expects the API at `http://127.0.0.1:8000/predict` (override with the `API_URL` environment variable).

### Run it with Docker

```bash
docker build -t fda-recall-triage .
docker run --rm -p 10000:10000 fda-recall-triage
```

Then open `http://localhost:10000`.

## Repository structure

```
FDA-Recall-Triage/
├── README.md
├── FEASIBILITY.md                  # feasibility note
├── Dockerfile                      # single container: FastAPI + Streamlit
├── .dockerignore
├── requirements.txt                # development environment
├── requirements-deploy.txt         # pinned deployment dependencies
├── models/
│   └── deployment/
│       └── fda_triage_fold4_v1.joblib
├── notebooks/
│   ├── 01_feasibility.ipynb        # sample-level feasibility checks
│   ├── 02_data_quality_eda.ipynb   # column-by-column data audit
│   ├── 03_data_cleaning.ipynb      # cleaning decisions -> recalls_clean.csv
│   ├── 04_eda.ipynb                # target, text, event and firm analysis
│   ├── 05_splits.ipynb             # rolling temporal folds + strict flag
│   ├── 06_baseline_models.ipynb    # evaluation harness, baselines, experiments
│   └── 07_calibration_thresholds.ipynb  # calibration, Class I threshold, test evaluation
├── src/
│   ├── api/main.py                 # FastAPI backend
│   ├── app/app.py                  # Streamlit frontend
│   ├── fetch.py                    # month-wise openFDA download with cache and retry
│   └── build_dataset.py            # combine raw JSON files, basic preparation
├── reports/                        # versioned result tables (fold-level and summary CSVs)
└── data/                           # not tracked (raw JSON cache and processed CSVs)
```

## How to reproduce the analysis

Requirements: Python with `requests`, `pandas`, `numpy`, `scikit-learn` (version matching `requirements-deploy.txt`), `matplotlib` and `jupyter`. The deployment environment uses Python 3.12; the earlier data notebooks were run on Python 3.14 with pandas 3.x. Run everything from the repository root.

1. **Download and combine the raw data** (needs internet; resumable, cached in `data/raw/full`):

   ```python
   from src.build_dataset import load_all, prep

   df = prep(load_all())
   df.drop(columns=["openfda"], errors="ignore").to_csv(
       "data/processed/enforcement_combined.csv", index=False)
   ```

   `load_all()` downloads every month up to the month before the current one. The dataset used here was downloaded in October 2026, so it ends in September 2026. To match it, change the stopping condition in `load_all()` so that months after September 2026 are skipped.

2. **Run the notebooks in order:** `03_data_cleaning` (creates `recalls_clean.csv`), `05_splits` (creates `temporal_splits.csv`), `06_baseline_models` and `07_calibration_thresholds` (write the tables in `reports/` and the model artifact). Notebooks `01`, `02` and `04` document the audit and EDA and are not required to rebuild the data.

Because recall data keeps being added to openFDA, a fresh download will contain more recent records than the cutoff above.

## Limitations

- **Text-only model.** Label noise caps achievable performance: the same event and text can carry different classes.
- **Class I flag.** It uses one global threshold and flags most food recalls (80%), so it is much less selective for food than for drugs. The 0.50 precision floor used to choose the threshold is an assumption about a review budget, not a standard.
- **Balanced class weights** increase recall for the minority classes at the cost of precision; the precision of Class III predictions is low.
- **Evaluation size.** Differences between the top models are within fold-to-fold variation; four test years are a small sample.
- **Deployed model scope.** It was trained on data up to 2023 and calibrated on 2024; later records are not used for training.
- **Input validation.** The vocabulary check rejects text with no known words but cannot tell whether other text is a real recall reason.
- **Weak or vague text.** In manual testing of the deployed app, "The packaging is blue" (not a recall reason) got a Class I probability of 18.0% and was flagged, just above the 0.17 threshold. "Product may be contaminated with Clostridium botulinum" was flagged at only 20.0%, with Class II at 75.8%.
- **Hosting.** The Render free instance spins down when idle, so the first request can be slow. There is no authentication or rate limiting.
- Firm names were normalised with basic rules and not checked manually; firm is used for analysis, not as a model feature.
- Device recalls are not included (different schema).

## Disclaimer

This is an educational project. It must not be used for regulatory, compliance or safety decisions.

## Author

**Mahadev Jadhav**, Pune, India
GitHub: [github.com/mahadevjadhav03](https://github.com/mahadevjadhav03) | LinkedIn: [linkedin.com/in/mahadevjadhav03](https://linkedin.com/in/mahadevjadhav03)
