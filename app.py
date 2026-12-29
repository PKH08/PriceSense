"""Phase 5 dashboard. Run with:  streamlit run app.py"""
import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st
from chatbot import advice, reply

DB = Path(__file__).parent / "prices.db"
st.title("PriceSense")
st.caption("Simulated data")
if not DB.exists():
    st.error("prices.db not found. Run etl.py, forecast.py and expert.py first.")
    st.stop()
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
