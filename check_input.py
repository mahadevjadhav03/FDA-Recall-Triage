import joblib

artifact = joblib.load("models/deployment/fda_triage_fold4_v1.joblib")
calibrator = artifact["calibrator"]
vectorizer = calibrator.estimator.estimator.named_steps["tfidf"]

print("vocabulary size:", len(vectorizer.vocabulary_))

tests = {
    "real recall reason": "Potential contamination with Listeria monocytogenes",
    "random letters 1": "asdfghjkl qwertyuiop",
    "random letters 2": "kjhkjhkjhsdf zxcvbnm",
    "numbers only": "12345 67890",
    "English, not a recall": "I went to the market and bought some apples",
}

for name, text in tests.items():
    known = vectorizer.transform([text]).nnz
    probs = calibrator.predict_proba([text])[0]
    print(f"{name:24} known terms: {known:2d} | probs: {probs.round(3)}")