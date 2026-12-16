"""Step 3: load the raw gold prices and the cleaned events into a DuckDB file.

We keep this step deliberately dumb: no business logic, just "land" the data
as tables so dbt can build on top of them. Timestamps are converted from
epoch milliseconds to proper UTC timestamps here, because that is a
format fix, not a business rule.
"""
import sys
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "macro.duckdb"
BID = ROOT / "raw/prices/xauusd-m5-bid-2023-01-01-2025-04-30.csv"
ASK = ROOT / "raw/prices/xauusd-m5-ask-2023-01-01-2025-04-30.csv"
EVT = ROOT / "data/clean/events_us_core.csv"

con = duckdb.connect(str(DB))
con.execute("create schema if not exists raw")

for name, path in [("prices_bid", BID), ("prices_ask", ASK)]:
    con.execute(f"""
        create or replace table raw.{name} as
        select (to_timestamp(timestamp / 1000.0) at time zone 'UTC')::timestamp as ts_utc,
               open, high, low, close
        from read_csv_auto('{path}')
    """)

con.execute(f"""
    create or replace table raw.events as
    select event_id, event_type, event_name,
           cast(release_utc as timestamp) as release_utc,
           cast(release_ny  as varchar)   as release_ny,
           time_source, actual, forecast, previous, surprise
    from read_csv_auto('{EVT}')
""")

# Simple sanity checks: fail loudly if anything is off.
checks = {
    "bid rows == 204245": con.execute("select count(*) from raw.prices_bid").fetchone()[0] == 204245,
    "ask rows == 204245": con.execute("select count(*) from raw.prices_ask").fetchone()[0] == 204245,
    "events == 72":       con.execute("select count(*) from raw.events").fetchone()[0] == 72,
    "bid/ask timestamps match": con.execute(
        "select count(*) from raw.prices_bid b join raw.prices_ask a using (ts_utc)").fetchone()[0] == 204245,
    "no ask < bid (close)": con.execute(
        "select count(*) from raw.prices_bid b join raw.prices_ask a using (ts_utc) where a.close < b.close").fetchone()[0] == 0,
    "ts_utc is plain UTC (first bar 2023-01-02 00:00)": str(con.execute(
        "select min(ts_utc) from raw.prices_bid").fetchone()[0]) == "2023-01-02 00:00:00",
}
bad = [k for k, v in checks.items() if not v]
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k)
sys.exit(1 if bad else 0)
