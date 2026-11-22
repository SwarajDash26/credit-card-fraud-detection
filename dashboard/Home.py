import streamlit as st

st.set_page_config(page_title="Card Fraud Detection", layout="wide")

st.title("US Credit Card Fraud Detection")
st.write(
    "A simulated US card-transaction dataset (2019–2025) grounded in real economic data, "
    "a hybrid LightGBM + Isolation Forest detector, and an honest look at how it holds up "
    "as prices, payment habits and fraud change over time."
)
st.markdown(
    """
- **Dataset**: what the data looks like and where it comes from
- **Distributions**: charts and observations about normal spending and fraud
- **Results**: model comparison, drift over time, retraining strategies
- **Scenarios**: launch a fraud attack and watch the models respond
"""
)
