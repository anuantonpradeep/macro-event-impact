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

## Step 5 - Events staging model (2026-12-16)

- `stg_events` (a view, 72 rows): one row per release, same columns as `raw.events`.
- Found a bug in the raw table: `release_ny` lost its New York clock time when the CSV was loaded and now shows UTC text
  (for example `18:00:00+00` for a 14:00 New York decision). The load step stays dumb, so staging rebuilds `release_ny` from
  `release_utc`. That handles daylight saving.
- 17 tests, all pass. Besides the usual not-null, unique and accepted-values checks:
  - every release is at the right New York time (08:30 for NFP and CPI, 14:00 for the Fed decision), which re-checks the Step 2
    timestamp problem on every run
  - every `release_utc` exists in `stg_prices`, so each release lands exactly on a 5-minute bar
  - surprise = actual - forecast, with a 1e-9 tolerance that only absorbs floating point noise

## Step 6 - Event windows (2026-12-16)

- `int_event_windows` (a view, 648 rows): each release lined up with the 9 five-minute bars from 2 before to 6 after.
  `bar_offset` 0 is the release bar, -1 the bar before it, +1 the bar after.
- 9 tests: exactly 9 distinct bars per event, no event missing, offsets only -2 to 6.

## Step 7 - Same-time-of-day baseline (2026-12-16)

- Question: what does a normal 5-minute bar look like at this time of day? The baseline is built from other days.
- Decisions:
  - Match on New York clock time, not UTC. The release is always 08:30 or 14:00 in New York, while its UTC time moves with
    daylight saving.
  - Any day counts as a baseline day, as long as the bar is not inside an event window and is not a flat bar.
  - Thursdays are left out of the 08:30 baseline. US weekly jobless claims come out every Thursday at 08:30. The median
    range in the 08:30 bar was 5.32 USD on Thursdays against 2.3 to 2.6 on Monday to Wednesday.
- `int_baseline_bars` has the individual baseline bars and `int_baseline` has one row per slot (clock time and offset).
  There are 430 baseline days at 08:30 and 577 at 14:00. 15 tests.
- Limit: Fridays are still high at 08:30 (3.41 USD). Other US releases at 08:30 are not in the calendar, so the 08:30
  baseline is somewhat too high. That makes the NFP and CPI effect look smaller than it is.

## Step 8 - Impact measures (2026-12-16)

- `fct_event_impact` (648 rows): each bar's range and spread against the baseline for the same slot.
  `rpt_impact_by_event_type` (27 rows) has the medians per event type and offset.
- Range in the release bar, as a multiple of a normal bar:

  | Event | Release bar | Normal bar | Multiple |
  |---|---|---|---|
  | Fed rate decision | 9.97 USD | 1.19 USD | 8.4x |
  | NFP | 13.51 USD | 2.59 USD | 5.2x |
  | CPI m/m | 15.07 USD | 2.59 USD | 5.8x |

  By about 15 minutes after, the range is 2 to 3 times normal.
- These multiples are smaller than the 11x, 10x and 7x in Step 2. Step 2 was a quick check against the prior hour, to prove
  the release times were right. The numbers here use the proper same-time-of-day baseline, so use these.
- Spread: 2.5 to 3.4 times normal in the bar that closes at the release (bar -1), and back to 1.1 to 1.3 times in the
  release bar. The spread is read at each bar's close. Step 11 looks inside the bar.
- 19 tests.

## Step 9 - Surprise analysis (2026-12-16)

- `fct_event_surprise` (72 rows): surprise, surprise group (below, in line, above forecast), release-bar range ratio,
  the gold move in the release bar and the gold move in the first 30 minutes.
  `rpt_surprise_by_group` and `rpt_surprise_correlation` summarise it. 17 tests.
- Compared within each event type only, because NFP is in thousands of jobs and CPI is in percentage points.
- Rank correlation (Spearman), so one extreme event like NFP +324k cannot dominate. Ties get the average rank. Surprises are
  rounded to 6 decimals only for ranking, to remove floating point noise like -0.1 vs -0.10000000000000003.
- Direction, release bar: NFP -0.73, CPI -0.76. First 30 minutes: NFP -0.63, CPI -0.54. Hotter data goes with gold falling.
  - NFP above forecast: gold up in the release bar in 6 of 18 events (33%). Below forecast: 8 of 9 (89%).
  - CPI above forecast: 1 of 7. Below forecast: 8 of 8.
- Size: surprise does not predict how big the move is. NFP 0.05, CPI 0.38.
- Fed decisions cannot be tested: 17 of 18 had a surprise of exactly zero.
- `scripts/permutation_test.py` shuffles the pairing 20,000 times to get p-values. Results are in
  `docs/permutation_test_results.txt`. Direction p-values are below 0.0001 (release bar) and 0.0004 to 0.0031 (30 minutes).
  Size: NFP p = 0.82, CPI p = 0.05.
- Spot check: NFP on 3 Feb 2023 beat by +324k and gold fell 17.13 USD in the release bar and 27.09 USD in 30 minutes.
- Only 27, 27 and 18 events from one 2-year period, so this is an association, not proof of cause.

## Step 10 - Charts (2026-12-16)

- `scripts/make_charts.py` writes three PNGs to `docs/charts/` from the dbt result tables: range multiple by minute,
  spread multiple by minute, and surprise against gold's move.
- Each event type keeps the same colour and marker in every chart. The three colours were checked for colour-blind
  separation. Orange and aqua are low contrast on white, so every line is labelled directly and has its own marker shape.
- Each chart was rendered and looked at. This caught a cut-off title and labels sitting on lines.

## Step 11 - Spread inside the release bar (2026-12-16)

- Question: the spread so far is read at each bar's close. Could a spike inside the release bar be hidden?
- Each bar has bid and ask open, high, low and close, so there are four spread readings per bar: open (ask open minus bid
  open), at the high (ask high minus bid high), at the low (ask low minus bid low) and close. The bid high and the ask high
  may not happen at the same instant, so the high and low readings are indications, not exact spreads.
- `rpt_inbar_spread` (108 rows: 3 event types, 9 bars, 4 readings) compares each reading with the same reading on baseline days.
  A test checks that its close reading equals the close spread already in `rpt_impact_by_event_type`. 8 tests, 98 in total.
- Release bar, as a multiple of a normal spread:

  | Event | Start of bar | At the low | At the high | Close |
  |---|---|---|---|---|
  | NFP | 2.7x | 2.3x | 1.9x | 1.2x |
  | CPI m/m | 2.6x | 2.6x | 1.4x | 1.1x |
  | Fed rate decision | 3.2x | 2.3x | 1.8x | 1.3x |

- The start of the release bar agrees with the close of the bar before it (correlation 0.94), so both describe the release
  instant. The spread is widest there, stays elevated while the price moves fast, and is back to normal by the close.
  No reading inside the release bar is wider than the one at its start.
- Still possible: a spike of a few seconds between readings. None shows in these data.
- Fourth chart: `docs/charts/spread_inside_release_bar.png`.

## Talking points
- "I tested the calendar before trusting it, found that most event times were placeholders, repaired them from the
  official schedule, and proved the repair with tests and with the market's own reaction."
- "Event studies depend on exact timestamps, so timezone and daylight-saving handling was the core engineering problem."
- "Raw data is immutable; every cleaning rule is code with a test, and anything dropped is logged with a reason."
- "The baseline is the same New York clock time on other days. When I checked it by weekday, Thursday 08:30 was twice as
  busy as other days because of jobless claims, so I took Thursdays out of that baseline."
- "A surprise tells you which way gold goes, not how far. The correlation is strong for direction and absent for size."
- "My first number for the release bar (about 11x) used a weak baseline. The same-time-of-day baseline gives 5 to 8x. I kept
  the better one and wrote down why they differ."

## Limits
- 5-minute bars only. The first minutes after a release cannot be measured, and a very short spread spike between the four
  readings in a bar would not show.
- The 08:30 baseline is too high because other 08:30 releases (Friday and others) are not in the calendar.
- 27 NFP, 27 CPI and 18 Fed events, from January 2023 to April 2025.
- Fed decisions have almost no surprise, so the surprise analysis covers NFP and CPI only.
- The calendar dataset is for educational and research use. Check its terms before the repository goes public.

## Next
1. Add the other 08:30 US releases to the calendar and exclude them from the baseline.
2. Add Nasdaq and compare it with gold.
