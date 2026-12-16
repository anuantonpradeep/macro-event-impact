# macro-event-impact

How much does gold (XAUUSD) move around scheduled US economic releases, and how much does the cost of trading rise?

The releases are NFP (jobs), CPI m/m (inflation) and the Fed rate decision: 72 events from January 2023 to April 2025.
The pipeline is dbt on DuckDB with 98 tests. `docs/PROJECT_LOG.md` records what was built, why, and what was found.

## Results

**1. The release bar is 5 to 8 times a normal bar.** Median range of the 5-minute bar at the release, against a normal bar
at the same New York clock time on other days: Fed decision 8.4x, CPI 5.8x, NFP 5.2x. It fades to 2 to 3 times normal
within about 15 minutes.

![Range as a multiple of a normal bar](docs/charts/range_ratio.png)

**2. The spread is widest at the instant of the release.** At the start of the release bar the spread is 2.6 to 3.2 times
normal. At the bar's high and low it is 1.4 to 2.6 times normal, and by the bar's close it is back to 1.1 to 1.3 times.
No reading inside the release bar is wider than the one at its start. A spike of a few seconds could still hide between
the four readings per bar, but none shows.

![Spread as a multiple of normal, bar by bar](docs/charts/spread_ratio.png)

![Spread at four points inside the release bar](docs/charts/spread_inside_release_bar.png)

**3. The surprise sets the direction of the move, not its size.** Data hotter than forecast goes with gold falling, softer
data with gold rising. Rank correlation between surprise and the gold move in the release bar: NFP -0.73, CPI -0.76
(permutation test p < 0.0001). The size of the surprise does not predict the size of the move (NFP 0.05, CPI 0.38). The
Fed decision cannot be tested: 17 of 18 had no surprise.

![Surprise against gold's move](docs/charts/surprise_direction.png)

These are associations in small samples (27 NFP, 27 CPI, 18 Fed decisions) from one 2-year period. They are not proof of cause.

## Limits

- Bars are 5 minutes, so the first minutes after a release cannot be measured. Inside a bar there are only four spread
  readings (open, high, low, close), and the high and low readings are indications, not exact spreads.
- The 08:30 baseline excludes Thursdays (weekly jobless claims) but other 08:30 releases are not in the calendar, so that
  baseline is somewhat too high and the NFP and CPI multiples are somewhat too low.
- Details and the reasons for each choice are in `docs/PROJECT_LOG.md`.

## How it is built

```
raw/ (Dukascopy prices, calendar)
  -> scripts/prepare_calendar.py       repaired calendar, 11 tests
  -> scripts/load_duckdb.py            raw.prices_bid, raw.prices_ask, raw.events
  -> dbt staging                       stg_prices, stg_events
  -> dbt intermediate                  int_event_windows, int_baseline_bars, int_baseline
  -> dbt marts                         fct_event_impact, fct_event_surprise and report tables
  -> scripts/make_charts.py            docs/charts/*.png
     scripts/permutation_test.py       docs/permutation_test_results.txt
```

## Reproduce

The raw files are not in this repository (size, and the data providers' terms). To recreate everything:

1. Create the environment: `python -m venv .venv && .venv/bin/pip install -r requirements.txt pandas`
2. Gold prices from Dukascopy, with Node installed:
   ```
   npx dukascopy-node -i xauusd -from 2023-01-01 -to 2025-04-30 -t m5 -p bid -f csv -dir ./raw/prices
   npx dukascopy-node -i xauusd -from 2023-01-01 -to 2025-04-30 -t m5 -p ask -f csv -dir ./raw/prices
   ```
3. Economic calendar: download `forex_factory_cache.csv` from the Hugging Face dataset `Tropstan/Forex_Factory_Calendar`
   into `raw/calendar/`. The dataset states it is for educational and research use, so check its terms before reuse.
4. Prepare the calendar: `.venv/bin/python scripts/prepare_calendar.py` (writes `data/clean/events_us_core.csv` and runs its tests)
5. Load DuckDB: `.venv/bin/python scripts/load_duckdb.py`
6. Build and test the models, from the repository root: `.venv/bin/dbt run` then `.venv/bin/dbt test`
7. Charts and p-values: `.venv/bin/python scripts/make_charts.py` and `.venv/bin/python scripts/permutation_test.py`

Check each data provider's terms of use before reusing the data.
