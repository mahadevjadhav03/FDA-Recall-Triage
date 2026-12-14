import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/predict")

EXAMPLES = {
    "Listeria contamination": "Possible contamination with Listeria monocytogenes",
    "Undeclared allergen": "Undeclared wheat allergen",
    "Sterility problem": "Lack of assurance of sterility: FDA inspection found the recalled products were produced under inadequate conditions",
    "Failed specification": "Failed dissolution specifications",
}

st.set_page_config(page_title="FDA Recall Triage", page_icon="💊", layout="centered")

st.title("FDA Recall Triage")
st.write(
    "Enter the reason text of an FDA drug or food recall. The model estimates the FDA "
    "classification (Class I, II or III) and flags recalls that should be reviewed first."
)
st.caption(
    "Educational project. Not for regulatory, compliance or safety decisions. "
    "Data: openFDA (U.S. FDA); this project is not affiliated with the FDA."
)

with st.expander("About this model"):
    st.markdown(
        """
- **Model:** TF-IDF + logistic regression with balanced class weights, probabilities calibrated with a sigmoid.
- **Training data:** FDA drug and food recalls reported up to 2023, calibrated on 2024 data.
- **Priority flag:** raised when the calibrated probability of Class I is at least 0.17. The threshold was chosen
  on calibration data, so that Class I precision stays at or above 0.50 in every calibration fold.
- **Evaluation (test years 2022 to 2025):** the flag caught about 97% of Class I recalls, with about 59% precision.
  It flagged about 56% of all recalls, and flagged far more food recalls (about 80%) than drug recalls (about 15%).
- **Limits:** text only; label noise in the FDA data; the model cannot judge whether a text is a genuine recall reason
  beyond checking that it contains words seen in training.
        """
    )

choice = st.selectbox("Try an example", ["(write my own)"] + list(EXAMPLES))
reason = st.text_area(
    "Recall description",
    value=EXAMPLES.get(choice, ""),
    height=150,
    placeholder="Enter the recall reason here...",
)

if st.button("Predict classification"):
    if not reason.strip():
        st.warning("Please enter a recall description.")
    else:
        try:
            response = requests.post(API_URL, json={"reason": reason}, timeout=30)

            if response.status_code == 422:
                # Either the input is too short or it has no words the model recognizes.
                detail = response.json().get("detail")
                if isinstance(detail, list):                      # validation error from the request schema
                    detail = "Please enter between 5 and 2000 characters."
                st.warning(detail)
            else:
                response.raise_for_status()
                result = response.json()

                if result["class_i_priority_flag"]:
                    st.error("Class I priority: review this recall first.")
                else:
                    st.success("Not flagged as Class I priority.")

                col1, col2 = st.columns(2)
                col1.metric("Predicted class", result["predicted_class"])
                col2.metric(
                    "Class I probability",
                    f"{result['class_i_probability']:.1%}",
                    help=f"Flag threshold: {result['threshold']:.0%}",
                )

                st.subheader("Calibrated class probabilities")
                for class_name, probability in result["class_probabilities"].items():
                    st.write(f"{class_name}: {probability:.1%}")
                    st.progress(float(probability))

        except requests.exceptions.HTTPError as e:
            st.error(f"The API returned an error: {e}")
        except requests.exceptions.RequestException as e:
            st.error(f"API connection failed: {e}")
