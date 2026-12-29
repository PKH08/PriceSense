"""Phase 4: rule-based expert system.  `python expert.py` runs it, `python expert.py test` checks each rule."""
import sqlite3, sys
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

DB = Path(__file__).parent / "prices.db"

def evaluate(history, min_price, today):
    """history: rows of one product (date, seller, price, in_stock). Returns (rule, action, reason) list."""
    latest = history["date"].max()
    # 1. stale data: stop
    if date.fromisoformat(latest) < today - timedelta(days=1):
        return [("stale_data", "NO ADVICE", f"Latest data is from {latest}")]
    now = history[history["date"] == latest].set_index("seller")
    if "Client" not in now.index:
        return [("no_client_price", "NO ADVICE", f"No client price on {latest}")]
    client = now.loc["Client"]
    # 2. below minimum price: stop
    if client["price"] < min_price:
        return [("below_min_price", "BLOCK", f"Client price {client['price']:.0f} is below minimum {min_price:.0f}")]

    results = []
    days = [latest, (date.fromisoformat(latest) - timedelta(days=1)).isoformat()]
    for rival in sorted(set(now.index) - {"Client"}):
        # 3. rival 10%+ cheaper (and in stock) on each of the last 2 days
        cheaper = []
        for day in days:
            rows = history[history["date"] == day].set_index("seller")
            cheaper.append("Client" in rows.index and rival in rows.index
                           and rows.loc[rival, "in_stock"] == 1
                           and rows.loc[rival, "price"] <= 0.9 * rows.loc["Client", "price"])
        if all(cheaper):
            price = now.loc[rival, "price"]
            note = "do not match, it is below your minimum" if price < min_price else "review your offer"
            results.append(("rival_cheaper", "ALERT", f"{rival} at {price:.0f} for 2 days; {note}"))
        # 4. rival out of stock
        if now.loc[rival, "in_stock"] == 0 and client["in_stock"] == 1:
            results.append(("rival_out_of_stock", "RAISE ADS", f"{rival} is out of stock"))
    # 5. client at 30-day low
    start = (date.fromisoformat(latest) - timedelta(days=29)).isoformat()
    own = history[(history["seller"] == "Client") & (history["date"] >= start)]
    if client["in_stock"] == 1 and len(own) >= 20 and client["price"] <= own["price"].min():
        results.append(("30_day_low", "PROMOTE", f"{client['price']:.0f} is the lowest in 30 days"))
    return results or [("none", "HOLD", "No rule fired")]

def main():
    con = sqlite3.connect(DB)
    prices = pd.read_sql("SELECT * FROM price_history", con)
    with con:
        con.execute("""CREATE TABLE IF NOT EXISTS recommendations (
            date TEXT, product_id INTEGER, rule TEXT, action TEXT, reason TEXT)""")
        for pid, name, min_price in con.execute("SELECT id, name, min_price FROM products").fetchall():
            history = prices[prices["product_id"] == pid]
            if history.empty:
                continue
            latest = history["date"].max()
            con.execute("DELETE FROM recommendations WHERE date=? AND product_id=?", (latest, pid))
            for rule, action, reason in evaluate(history, min_price, date.today()):
                con.execute("INSERT INTO recommendations VALUES (?,?,?,?,?)", (latest, pid, rule, action, reason))
                print(f"{name}: {action} - {reason}")
    con.close()

def test():
    today = date.today()
    def data(client=1000, rival=1000, stock=1, age=0, days=25, last_client=None):
        rows = []
        for i in range(days):
            d = (today - timedelta(days=age + days - 1 - i)).isoformat()
            price = last_client if (last_client and i == days - 1) else client
            rows += [(d, "Client", price, 1), (d, "RivalA", rival, stock)]
        return pd.DataFrame(rows, columns=["date", "seller", "price", "in_stock"])
    cases = {
        "stale_data": data(age=3),
        "below_min_price": data(client=700),
        "rival_cheaper": data(rival=850),
        "rival_out_of_stock": data(stock=0),
        "30_day_low": data(last_client=950),
    }
    for rule, frame in cases.items():
        fired = [r[0] for r in evaluate(frame, 800, today)]
        print("PASS" if rule in fired else "FAIL", rule, fired)

if __name__ == "__main__":
    test() if sys.argv[1:] == ["test"] else main()
