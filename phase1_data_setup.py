"""Phase 1: simulated daily price feed (made-up data, not real prices).

python phase1_data_setup.py setup    -> create data, deliver 35 days of history
python phase1_data_setup.py release  -> deliver the next day's file
"""
import csv, random, shutil, sys
from datetime import date, timedelta
from pathlib import Path

BASE = Path(__file__).parent / "data"
INCOMING, PENDING = BASE / "incoming", BASE / "pending"   # ETL reads only incoming
PRODUCTS = [(1, "Wireless Earbuds", 1600, 1999), (2, "Smart Watch", 2400, 2999)]  # id, name, min, usual
SELLERS = ["Client", "RivalA", "RivalB"]
FIELDS = ["date", "product_id", "seller", "price", "in_stock"]

def setup(total=45, history=35):
    if BASE.exists():
        sys.exit("data folder already exists; delete it to start again")
    INCOMING.mkdir(parents=True)
    PENDING.mkdir()
    random.seed(42)
    with open(BASE / "products.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "min_price"])
        w.writerows(p[:3] for p in PRODUCTS)
    start = date.today() - timedelta(days=history)
    for i in range(total):
        day = start + timedelta(days=i)
        rows = []
        for pid, _, _, usual in PRODUCTS:
            for seller in SELLERS:
                price = round(usual * random.uniform(0.92, 1.08))
                if seller == "RivalA" and i % 14 in (5, 6):     # 2-day discount
                    price = round(usual * 0.82)
                stock = 0 if random.random() < 0.05 else 1
                rows.append([day.isoformat(), pid, seller, price, stock])
        rows.append(list(rows[0]))                              # duplicate row to clean
        if i % 9 == 0:
            rows[2][3] = ""                                     # missing price to clean
        folder = INCOMING if i < history else PENDING
        with open(folder / f"prices_{day}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(FIELDS)
            w.writerows(rows)
    print(f"{history} files in incoming, {total - history} waiting in pending")

def release():
    files = sorted(PENDING.glob("prices_*.csv"))
    if not files:
        print("No more files to deliver")
        return
    shutil.move(str(files[0]), str(INCOMING / files[0].name))
    print("Delivered", files[0].name)

if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "setup":
        setup()
    elif command == "release":
        release()
    else:
        print(__doc__)
