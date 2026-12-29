"""Phase 2: load every new file in data/incoming into SQLite. Safe to run repeatedly."""
import logging, sqlite3
from datetime import datetime
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DB = ROOT / "prices.db"
REQUIRED = ["date", "product_id", "seller", "price", "in_stock"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT, min_price REAL);
CREATE TABLE IF NOT EXISTS price_history (
    product_id INTEGER, date TEXT, seller TEXT, price REAL, in_stock INTEGER,
    PRIMARY KEY (product_id, date, seller));
CREATE TABLE IF NOT EXISTS load_log (batch TEXT PRIMARY KEY, time TEXT, rows INTEGER);
CREATE VIEW IF NOT EXISTS price_changes AS
    SELECT *, price - LAG(price) OVER (PARTITION BY product_id, seller ORDER BY date) AS change
    FROM price_history;
"""

def extract(path):
    df = pd.read_csv(path)
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    return df[REQUIRED]

def transform(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["product_id", "price", "in_stock"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna()
    df = df[(df["price"] > 0) & df["in_stock"].isin([0, 1])]
    return df.drop_duplicates(subset=["product_id", "date", "seller"])

def load(con, df, name):
    with con:  # one transaction per file: all or nothing
        before = con.total_changes
        con.executemany("INSERT OR IGNORE INTO price_history (product_id, date, seller, price, in_stock) VALUES (?,?,?,?,?)",
                        df[["product_id", "date", "seller", "price", "in_stock"]].values.tolist())
        added = con.total_changes - before
        con.execute("INSERT INTO load_log VALUES (?,?,?)", (name, datetime.now().isoformat(timespec="seconds"), added))
    return added

def main():
    logging.basicConfig(filename=ROOT / "etl.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    with con:
        products = pd.read_csv(DATA / "products.csv")
        con.executemany("INSERT OR REPLACE INTO products VALUES (?,?,?)", products[["id", "name", "min_price"]].values.tolist())
    done = {row[0] for row in con.execute("SELECT batch FROM load_log")}
    new = [p for p in sorted((DATA / "incoming").glob("*.csv")) if p.name not in done]
    total = failed = 0
    for path in new:
        try:
            raw = extract(path)
            clean = transform(raw)
            added = load(con, clean, path.name)
            total += added
            logging.info("%s: read %d, loaded %d", path.name, len(raw), added)
        except Exception as error:  # a bad file is logged and retried next run
            failed += 1
            logging.error("%s: %s", path.name, error)
    con.close()
    print(f"{len(new)} new files, {total} rows loaded, {failed} failed")

if __name__ == "__main__":
    main()
