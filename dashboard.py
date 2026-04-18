from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from wedgehunter.config import load_config
from wedgehunter.quiet_loggers import quiet_yfinance_and_deps
from wedgehunter.scanner import RESULTS_CSV_NAME, run_scan

quiet_yfinance_and_deps()

st.set_page_config(page_title="WedgeHunter", layout="wide")
st.title("WedgeHunter - Autonomous Pre-Breakout Falling Wedge Scanner")
st.caption("Auto-refresh is enabled every 5 minutes to pick up autonomous runner updates.")
st.markdown("<meta http-equiv='refresh' content='300'>", unsafe_allow_html=True)

config = load_config()
output_dir = Path(config["runtime"]["output_dir"])
results_file = output_dir / RESULTS_CSV_NAME

col1, col2, col3, col4 = st.columns(4)
min_score = col1.slider("Score >= ", min_value=0, max_value=100, value=70)
selected_timeframe = col2.selectbox("Timeframe", options=["All"] + config["scanner"]["timeframes"])
exclude_penny = col3.checkbox("Exclude Penny Stocks", value=True)
run_now = col4.button("Run Scan Now")

if run_now or (not results_file.exists()):
    with st.spinner("Running scan..."):
        df = run_scan(config)
else:
    df = pd.read_csv(results_file) if results_file.exists() else pd.DataFrame()

if df.empty:
    st.info("No setups found yet.")
else:
    sector_options = ["All"] + sorted(df["Sector"].dropna().unique().tolist())
    sector_filter = st.selectbox("Sector", sector_options)
    filtered = df[df["Overall Score (0-100)"] >= min_score]
    if selected_timeframe != "All":
        filtered = filtered[filtered["Timeframe"] == selected_timeframe]
    if sector_filter != "All":
        filtered = filtered[filtered["Sector"] == sector_filter]
    if exclude_penny:
        filtered = filtered[~filtered["Is Penny Stock"]]

    def highlight(row: pd.Series) -> list[str]:
        score = row["Overall Score (0-100)"]
        if score > 80:
            return ["background-color: #e6ffed"] * len(row)
        if 70 <= score <= 80:
            return ["background-color: #fff8db"] * len(row)
        return [""] * len(row)

    ordered_cols = [
        "Company Name",
        "Ticker",
        "Sector",
        "Market Cap",
        "Current Price",
        "Is Penny Stock",
        "Recent Split History",
        "Recent Secondary Offering",
        "Avg Daily Volume",
        "Timeframe",
        "% to Upper Wedge Line",
        "Overall Score (0-100)",
        "Nearest Bullish FVG Target",
        "Projected Measured-Move Target",
        "RSI Value + Curl-Up Status",
        "UT Bot Status",
        "Volume Trend",
        "RSI Divergence Flag",
        "Short Interest %",
        "Date Detected",
    ]
    display = filtered.copy()
    display["Ticker"] = display["Ticker (clickable TradingView link)"]
    display = display[ordered_cols]

    st.dataframe(
        display.style.apply(highlight, axis=1),
        use_container_width=True,
        column_config={
            "Ticker": st.column_config.LinkColumn("Ticker (clickable TradingView link)"),
        },
    )

    st.download_button(
        label="Export CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="wedgehunter_export.csv",
        mime="text/csv",
    )

