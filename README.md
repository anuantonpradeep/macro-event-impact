# macro-event-impact

How much does gold (XAUUSD) move around scheduled US economic releases, and how much does the cost of trading rise?
Work in progress: the data-preparation step is done; the dbt + DuckDB models come next. Nasdaq will be added after gold.

See `docs/PROJECT_LOG.md` for what was built, why, and what was found.

## Status
- Gold 5-minute bid and ask prices: downloaded and checked
- US event calendar (NFP, CPI m/m, Fed rate decision): repaired, 72 events, 11 of 11 tests pass
- Next: load into DuckDB, build dbt models, charts

## Reproduce the data step
The raw files are not in this repository (size, and the data providers' terms). To recreate them:

1. Gold prices from Dukascopy, with Node installed:
   ```
   npx dukascopy-node -i xauusd -from 2023-01-01 -to 2025-04-30 -t m5 -p bid -f csv -dir ./raw/prices
   npx dukascopy-node -i xauusd -from 2023-01-01 -to 2025-04-30 -t m5 -p ask -f csv -dir ./raw/prices
   ```
2. Economic calendar: download `forex_factory_cache.csv` from the Hugging Face dataset `Tropstan/Forex_Factory_Calendar`
   into `raw/calendar/`. The dataset states it is for educational and research use, so check its terms before reuse.
3. Run `python scripts/prepare_calendar.py` (needs pandas). It writes `data/clean/events_us_core.csv` and runs the tests.

Check each data provider's terms of use before reusing the data.
