"""Phase 5: offline keyword chatbot. Also supplies the advice shown on the dashboard."""
import re
from datetime import date, timedelta

def rows(con, sql, *args):
    return con.execute(sql, args).fetchall()

def advice(con, pid):
    latest = rows(con, "SELECT MAX(date) FROM price_history WHERE product_id=?", pid)[0][0]
    if not latest or date.fromisoformat(latest) < date.today() - timedelta(days=1):
        return [("NO ADVICE", f"Data is old or missing (latest: {latest})")]
    saved = rows(con, "SELECT action, reason FROM recommendations WHERE product_id=? AND date=?", pid, latest)
    return saved or [("NO ADVICE", "Run expert.py on the latest data first")]

def reply(con, question, pid):
    words = set(re.findall(r"[a-z0-9]+", question.lower()))
    for product_id, name in rows(con, "SELECT id, name FROM products"):
        if words & set(name.lower().split()) - {"smart", "wireless"}:
            pid = product_id  # product named in the question
    name = rows(con, "SELECT name FROM products WHERE id=?", pid)[0][0]

    if words & {"forecast", "predict", "tomorrow", "next"}:
        found = rows(con, "SELECT date, predicted_price FROM forecasts WHERE product_id=? AND seller='Client' ORDER BY date DESC LIMIT 1", pid)
        return f"{name}: forecast for {found[0][0]} is Rs {found[0][1]:.0f}." if found else "No forecast yet. Run forecast.py."
    if words & {"should", "advice", "alert", "alerts", "cut", "promote", "why"}:
        return f"{name}: " + " ".join(f"{action}: {reason}." for action, reason in advice(con, pid))
    if words & {"low", "lowest"}:
        low = rows(con, """SELECT MIN(price) FROM price_history WHERE product_id=? AND seller='Client'
            AND date >= (SELECT date(MAX(date), '-29 days') FROM price_history WHERE product_id=?)""", pid, pid)[0][0]
        return f"{name}: your 30-day low is Rs {low:.0f}."
    if words & {"price", "prices", "rival", "rivals", "competitor", "competitors"}:
        found = rows(con, """SELECT seller, price, in_stock, date FROM price_history WHERE product_id=?
            AND date=(SELECT MAX(date) FROM price_history WHERE product_id=?) ORDER BY seller""", pid, pid)
        parts = [f"{s} Rs {p:.0f}" + ("" if stock else " (out of stock)") for s, p, stock, _ in found]
        return f"{name} on {found[0][3]}: " + ", ".join(parts) + "."
    return "I can answer about price, rivals, 30-day low, forecast, or what you should do."
