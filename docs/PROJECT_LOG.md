# Project log: macro-event-impact

A plain-English record of what was built, why, and what was found. Written so you can explain every decision.

## The idea in one paragraph
Scheduled economic releases (US jobs data, inflation, Fed decisions) are known in advance by time, though not by result.
When they land, gold moves sharply and trading gets more expensive for a while. This project measures that: how big the
move is, how long it lasts, how much the spread widens, and whether a bigger "surprise" (actual minus forecast) gives a
bigger move. It is built as a tested dbt + DuckDB pipeline so every number can be traced and checked.

## Decisions so far
| Decision | Why |
|---|---|
| Gold (XAUUSD) first, Nasdaq later | Both react to US releases; starting with one keeps each step understandable |
| Dukascopy 5-minute bars, bid AND ask | Pulling bid and ask separately lets us compute the real spread (ask minus bid) |
| Forex Factory calendar dataset (Hugging Face) | Free, covers 2007 to April 2025, includes actual, forecast and previous so we can measure surprise |
| Window 2023-01-01 to 2025-04-07 | Prices start 2023; the calendar ends 2025-04-07 |
| Start with 3 events: NFP, CPI m/m, Fed rate decision | The most market-moving US releases, and each has a single clear release time |
| Raw files are never edited | Cleaning happens in code, so the original data stays as the source of truth |

## Step 1: Gold prices (downloaded and checked)
- Two files: bid and ask, 204,245 five-minute bars each, 2 Jan 2023 to 29 Apr 2025, identical timestamps.
- Checks passed: no duplicates, no missing values, no impossible bars, ask never below bid.
- Average spread is about $0.48 (median $0.38). It jumps around 21:00 to 22:00 UTC, the daily market break.
- 19% of bars are "flat" (open = high = low = close, so nothing traded). Many look like Sundays when the market is
  closed. Rule: flag them and keep them out of the normal-volatility baseline, otherwise "normal" looks calmer than it is.
- Only 2 genuine gaps inside the trading week: 25 December and 1 January.

## Step 2: Economic calendar (found a problem, fixed it, proved the fix)
**The problem.** The calendar's timestamps looked fine but failed a simple check: US jobs data is released at 08:30 New
York time, yet the file put it at 15:30. Two causes:
1. About 75% of our events (including every NFP and CPI row) store a placeholder time of 00:00:00. Only the date is real.
2. Rows with a real time label summer times as +04:30, but they only make sense when read as +03:30. Iran stopped using
   daylight saving in 2022; the dataset's labels did not follow.

**The fix** (scripts/prepare_calendar.py):
- Read recorded clock times as +03:30.
- Set each event's time from its official New York schedule (08:30 NFP and CPI, 14:00 Fed decision). Converting from New
  York time handles daylight saving, so 08:30 becomes 13:30 UTC in winter and 12:30 UTC in summer.
- Parse actual and forecast into numbers and compute surprise = actual - forecast.
- Drop events with no price data at release time. One was dropped: NFP on Good Friday, 7 April 2023, when the gold feed
  was closed.

**The proof** (11 of 11 tests pass):
- Hypothesis test: of 18 rows with a real recorded time in our window, all 18 match the official New York time.
  Before 2023 only about half matched, which fits the stale daylight-saving labels, so we only trust it from 2023.
  Caveat: those 18 rows are all Fed decisions. NFP and CPI times come from the official schedule, not from the data.
- Market check (independent of the calendar): in the release bar, gold moves about 11x its normal size for NFP, 10x for
  CPI and 7x for Fed decisions (medians), compared with the prior hour. If our times were wrong, there would be no spike.
- Structure checks: no duplicate events, NFP always on a Friday, Fed decisions Tuesday to Thursday, 28 NFP in 28 months.

**Result:** 72 clean events: 27 NFP, 27 CPI, 18 Fed decisions, saved to data/clean/events_us_core.csv.

## Talking points
- "I tested the calendar before trusting it, found that most event times were placeholders, repaired them from the
  official schedule, and proved the repair with tests and with the market's own reaction."
- "Event studies depend on exact timestamps, so timezone and daylight-saving handling was the core engineering problem."
- "Raw data is immutable; every cleaning rule is code with a test, and anything dropped is logged with a reason."

## Still to come
1. Load the raw prices and clean events into DuckDB, plus a scripted price data-quality report.
2. dbt models: staging, event windows, same-time-of-day baseline, impact measures, surprise analysis.
3. Charts, README and GitHub repository (personal account anuantonpradeep). Nasdaq added after gold works.

## Step 3 - Flat-bar check and DuckDB load (2026-12-10)

- Flat-bar check: for all 72 events, none of the bars from 2 before to 6 after the release is flat or missing.
  Median bar range jumps from about 1.3-2.4 USD just before the release to about 10-16 USD in the release bar,
  and decays over the next 6 bars. So volatility numbers at release time are trustworthy.
- `scripts/load_duckdb.py` lands the data in `data/macro.duckdb` (git-ignored) as `raw.prices_bid`,
  `raw.prices_ask` (epoch ms converted to UTC timestamps) and `raw.events`. It has 6 sanity checks, all passing.
- Limit to remember: 5-minute bars only, so the first minutes after a release cannot be measured precisely.
- Next: dbt project (staging, event windows, same-time-of-day baseline, impact measures).

## Step 4 - dbt project and the staging model (2026-12-10)

- Set up dbt (dbt-core + dbt-duckdb) in a virtual environment (`.venv`, git-ignored). Versions are pinned in
  `requirements.txt`. The dbt project lives at the repo root; `profiles.yml` uses the relative path
  `data/macro.duckdb`, so dbt is run from the repo root with no hardcoded paths.
- Declared the raw tables as dbt sources (`models/staging/sources.yml`) so dbt tracks where data comes from.
- Built `stg_prices` (a view, one row per 5-minute bar): bid and ask joined on timestamp, mid price for open, high,
  low and close, `spread` = ask close - bid close, and an `is_flat_bar` flag.
  - Decision: flat bars are flagged, never deleted. The baseline model will decide what to exclude.
  - Decision: mid high/low is the average of the bid and ask extremes. It is an approximation, fine for comparing
    5-minute ranges.
  - Decision: inner join, because the load step already proved both files have identical timestamps. The tests
    would catch it if that stopped being true.
- Tests (13, all pass): not-null on the timestamp and every price column, unique timestamp, and a custom test that
  ask is never below bid on open, high, low and close.
- Checked: 204,245 rows, 19.4% flat bars, median spread 0.38, mid always between bid and ask. All match the earlier
  price checks.
- How to run: `.venv/bin/dbt run` then `.venv/bin/dbt test` from the repo root.
- Next model: `stg_events` (clean the 72 events, rename columns), then the event-window model that lines each
  release up with the bars from 2 before to 6 after it.
