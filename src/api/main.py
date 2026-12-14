import re
from pathlib import Path

import joblib
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="FDA Recall Triage API",
    description="Predicts the FDA classification of a recall from its reason text and flags likely Class I recalls.",
    version="1.1.0",
)

# ---------------------------------------------------------------------------
# Load the frozen model artifact (trained on years <= 2023, calibrated on 2024)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BASE_DIR / "models" / "deployment" / "fda_triage_fold4_v1.joblib"

artifact = joblib.load(MODEL_PATH)

calibrator = artifact["calibrator"]
CLASS_I_THRESHOLD = artifact["threshold"]
CLASSES = artifact["classes"]

# The calibrator wraps the frozen TF-IDF + logistic regression pipeline.
# The vectorizer is used only to check that the input contains words the model knows.
vectorizer = calibrator.estimator.estimator.named_steps["tfidf"]

CLASS_I = CLASSES.index("Class I")
CLASS_II = CLASSES.index("Class II")
CLASS_III = CLASSES.index("Class III")

print("ML model loaded successfully!")
print("Calibration:", artifact["method"])
print("Threshold:", CLASS_I_THRESHOLD)
print("Classes:", CLASSES)


def normalize_text(text: str) -> str:
    """Same normalisation as in training: lowercase and collapse whitespace."""
    return re.sub(r"\s+", " ", text.lower()).strip()


# ---------------------------------------------------------------------------
# Request schema
# ---------------------------------------------------------------------------
class RecallRequest(BaseModel):
    reason: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Recall reason must contain 5 to 2000 characters",
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/")
def home():
    return {"message": "FDA Recall Triage API is running!"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "calibration": artifact["method"],
        "class_i_threshold": CLASS_I_THRESHOLD,
    }


@app.post("/predict")
def predict_recall(request: RecallRequest):
    text = normalize_text(request.reason)

    # Input check. It must stay BEFORE the try block: an HTTPException raised
    # inside a "try ... except Exception" would be caught and turned into a 500.
    known_terms = int(vectorizer.transform([text]).nnz)

    if known_terms == 0:
        raise HTTPException(
            status_code=422,
            detail=(
                "The text contains no words the model recognizes from FDA recall "
                "descriptions, so no prediction was made."
            ),
        )

    try:
        probabilities = calibrator.predict_proba([text])[0]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {e}")

    p_class_i = float(probabilities[CLASS_I])
    flagged = p_class_i >= CLASS_I_THRESHOLD

    # Frozen decision rule from the evaluation notebook:
    # Class I if calibrated P(Class I) >= threshold, otherwise the more probable of Class II / Class III.
    if flagged:
        predicted_class = "Class I"
    elif probabilities[CLASS_II] >= probabilities[CLASS_III]:
        predicted_class = "Class II"
    else:
        predicted_class = "Class III"

    return {
        "predicted_class": predicted_class,
        "class_probabilities": {
            class_name: round(float(p), 4) for class_name, p in zip(CLASSES, probabilities)
        },
        "class_i_probability": round(p_class_i, 4),
        "class_i_priority_flag": bool(flagged),
        "threshold": CLASS_I_THRESHOLD,
        "known_terms": known_terms,
    }
