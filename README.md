# PriceSense

Offline price monitoring pipeline: daily CSV files -> ETL -> SQLite -> forecast -> rule-based expert system -> Streamlit dashboard and keyword chatbot.

**All data is simulated.** Results are not evidence about real markets.

## Setup

    pip install -r requirements.txt
    python phase1_data_setup.py setup
    python run_pipeline.py
    streamlit run app.py --browser.gatherUsageStats false

## Daily run

`python run_pipeline.py --simulate` delivers the next day's file and processes it (10 demo days).
Without `--simulate` it processes whatever new files are in `data/incoming`.

Linux or macOS (`crontab -e`, use full paths):

    0 9 * * * /usr/bin/python3 /path/to/price-monitor/run_pipeline.py --simulate

Windows (Command Prompt, use your own paths):

    schtasks /create /tn PriceSense /sc daily /st 09:00 /tr "C:\path\python.exe C:\path\price-monitor\run_pipeline.py --simulate"

The laptop must be on at the scheduled time.

## Expert rules, in priority order

1. Data older than a day: no advice
2. Client price below minimum: block
3. Rival 10% cheaper for 2 days: alert
4. Rival out of stock: raise ads
5. Client at 30-day low: promote

`python expert.py test` checks each rule.

## Forecast

Linear regression against a 7-day moving average, walk-forward test on the last 10 days. On the sample data the gain was marginal.
