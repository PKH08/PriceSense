"""Phase 5 dashboard. Run with:  streamlit run app.py"""
import sqlite3
import subprocess
import sys
from pathlib import Path
import pandas as pd
import streamlit as st
from chatbot import advice, reply

ROOT = Path(__file__).parent
DB = ROOT / "prices.db"
DATA = ROOT / "data"
st.title("PriceSense")
st.caption("Simulated data")
if not DB.exists():
    if not DATA.exists():
        setup = subprocess.run(
            [sys.executable, str(ROOT / "phase1_data_setup.py"), "setup"],
            capture_output=True,
            text=True,
        )
        if setup.returncode:
            st.error(f"Could not create simulated data: {setup.stderr.strip() or setup.stdout.strip()}")
            st.stop()
    required = [DATA / "products.csv", DATA / "incoming"]
    if not all(path.exists() for path in required):
        st.error("Simulated data is incomplete. Run python phase1_data_setup.py setup.")
        st.stop()
    pipeline = subprocess.run(
        [sys.executable, str(ROOT / "run_pipeline.py")],
        capture_output=True,
        text=True,
    )
    if pipeline.returncode:
        st.error(f"Could not create prices.db: {pipeline.stderr.strip() or pipeline.stdout.strip()}")
        st.stop()
    st.rerun()
con = sqlite3.connect(DB)

products = dict(con.execute("SELECT name, id FROM products").fetchall())
name = st.selectbox("Product", list(products))
pid = products[name]

history = pd.read_sql("SELECT date, seller, price FROM price_history WHERE product_id=?", con, params=(pid,))
chart = history.pivot(index="date", columns="seller", values="price")
forecast = con.execute("SELECT date, predicted_price FROM forecasts WHERE product_id=? AND seller='Client' ORDER BY date DESC LIMIT 1", (pid,)).fetchone()
if forecast and forecast[0] > chart.index.max():
    last = chart["Client"].last_valid_index()
    chart.loc[last, "Client forecast"] = chart.loc[last, "Client"]
    chart.loc[forecast[0], "Client forecast"] = forecast[1]
st.subheader("Price trend")
st.line_chart(chart)

st.subheader("Active alerts")
for action, reason in advice(con, pid):
    show = st.info if action in ("HOLD", "PROMOTE", "RAISE ADS") else st.warning
    show(f"**{action}**: {reason}")

st.subheader("Ask a question")
question = st.chat_input("e.g. Should I cut the watch price?")
if question:
    st.chat_message("user").write(question)
    st.chat_message("assistant").write(reply(con, question, pid))
