"""Phase 3: 30-day analysis, then test two forecasts and save next-day predictions."""
import sqlite3
from pathlib import Path
import pandas as pd
from sklearn.linear_model import LinearRegression

DB = Path(__file__).parent / "prices.db"
TEST_DAYS = 10

ANALYSIS = """
WITH recent AS (
    SELECT * FROM price_history
    WHERE date >= (SELECT date(MAX(date), '-29 days') FROM price_history)),
stats AS (
    SELECT product_id, seller, ROUND(AVG(price)) AS avg_30d, MIN(price) AS low_30d
    FROM recent GROUP BY product_id, seller)
SELECT s.*, s.avg_30d - c.avg_30d AS gap_vs_client
FROM stats s JOIN stats c ON c.product_id = s.product_id AND c.seller = 'Client'
ORDER BY s.product_id, s.seller
"""

def features(prices):
    # for each day, use only what was known the day before
    return pd.DataFrame({"last": prices.shift(1), "avg7": prices.shift(1).rolling(7).mean()})

def regression(history):
    data = features(history).assign(target=history).dropna()
    model = LinearRegression().fit(data[["last", "avg7"]], data["target"])
    next_row = pd.DataFrame({"last": [history.iloc[-1]], "avg7": [history.tail(7).mean()]})
    return float(model.predict(next_row)[0])

def moving_average(history):
    return float(history.tail(7).mean())

MODELS = {"moving_average": moving_average, "linear_regression": regression}

def main():
    con = sqlite3.connect(DB)
    print(pd.read_sql(ANALYSIS, con).to_string(index=False))
    prices = pd.read_sql("SELECT * FROM price_history ORDER BY date", con)
    groups = [(key, g["price"].reset_index(drop=True), g["date"].max())
              for key, g in prices.groupby(["product_id", "seller"])]
    if min(len(series) for _, series, _ in groups) < TEST_DAYS + 15:
        raise SystemExit("Not enough history yet to test the models")

    # walk forward: predict each test day using earlier days only
    errors = {name: [] for name in MODELS}
    for _, series, _ in groups:
        for i in range(len(series) - TEST_DAYS, len(series)):
            for name, model in MODELS.items():
                errors[name].append(abs(model(series[:i]) - series[i]))
    scores = {name: sum(e) / len(e) for name, e in errors.items()}
    for name, score in scores.items():
        print(f"{name}: average error Rs {score:.1f}")
    best = min(scores, key=scores.get)
    print("Using:", best)

    with con:
        con.execute("""CREATE TABLE IF NOT EXISTS forecasts (
            date TEXT, product_id INTEGER, seller TEXT, predicted_price REAL, model TEXT,
            PRIMARY KEY (date, product_id, seller))""")
        for (product, seller), series, last_date in groups:
            next_date = (pd.Timestamp(last_date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            con.execute("INSERT OR REPLACE INTO forecasts VALUES (?,?,?,?,?)",
                        (next_date, int(product), seller, round(MODELS[best](series)), best))
    con.close()

if __name__ == "__main__":
    main()
