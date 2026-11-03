"""Step 2 of the data step: turn the raw Forex Factory calendar into a clean, trustworthy event table.

WHY THIS EXISTS
The raw calendar has two timestamp problems (found by checking, see docs/PROJECT_LOG.md):
  1. ~75% of US high-impact rows in our window have a placeholder clock time of 00:00:00 (only the DATE is real).
  2. Rows with a real time carry a +04:30 offset label in summer that is wrong; the clock times only make
     sense if every row is read as +03:30 (Iran dropped daylight saving in 2022, the dataset's label did not).
An event study is only as good as its event timestamps, so we repair them and then PROVE the repair works.

WHAT IT DOES
  a. Keep only US, high-impact events of the types we study first: NFP, CPI m/m, Fed rate decision.
  b. Set each event's release time from the OFFICIAL schedule in New York time (08:30 NFP and CPI, 14:00 Fed
     decision). Converting from New York time handles daylight saving: 08:30 is 13:30 UTC in winter, 12:30 in summer.
  c. Test the +03:30 hypothesis on rows that DO have a recorded time (our window only: 2023 onwards).
  d. Drop events that have no gold price data at their release time (market closed), and log them.
  e. Parse actual / forecast / previous into numbers and compute the surprise (actual - forecast).
  f. Independent check using the MARKET: gold should move much more in the release bar than in the hour before.
  g. Write data/clean/events_us_core.csv and docs/calendar_repair_report.txt. Exit code 1 if any test fails.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_CAL = ROOT / "raw/calendar/forex_factory_cache.csv"
RAW_BID = ROOT / "raw/prices/xauusd-m5-bid-2023-01-01-2025-04-30.csv"
OUT = ROOT / "data/clean/events_us_core.csv"
REPORT = ROOT / "docs/calendar_repair_report.txt"

NY = "America/New_York"
WINDOW_START = pd.Timestamp("2023-01-01", tz="UTC")
WINDOW_END = pd.Timestamp("2025-04-08", tz="UTC")  # the calendar dataset ends 2025-04-07
BAR = pd.Timedelta(minutes=5)

# Calendar event name -> (our event_type, official release time in New York as "HH:MM")
EVENT_RULES = {
    "Non-Farm Employment Change": ("NFP", "08:30"),
    "CPI m/m": ("US_CPI", "08:30"),
    "Federal Funds Rate": ("FOMC_RATE", "14:00"),
}

lines: list[str] = []


def say(msg: str = "") -> None:
    print(msg)
    lines.append(msg)


def parse_value(raw) -> float:
    """'223K' -> 223.0 (thousands), '0.4%' -> 0.4, '<0.1%' -> 0.1. The unit is NOT converted: actual and
    forecast of one event type always share a unit, so their difference (the surprise) is meaningful."""
    if pd.isna(raw):
        return float("nan")
    s = re.sub(r"^[<>]", "", str(raw).strip().replace(",", ""))
    m = re.match(r"^(-?\d+(?:\.\d+)?)\s*([KMBT%]?)$", s)
    return float(m.group(1)) if m else float("nan")


def main() -> int:
    cal = pd.read_csv(RAW_CAL, usecols=["DateTime", "Currency", "Impact", "Event", "Actual", "Forecast", "Previous"])
    say(f"raw calendar rows: {len(cal):,}")

    # --- a. filter ---------------------------------------------------------------------------------------------------
    cal = cal[(cal.Currency == "USD") & (cal.Impact == "High Impact Expected") & cal.Event.isin(EVENT_RULES)].copy()

    # --- c (setup). recorded clock time, read as UTC+03:30 (the hypothesis) --------------------------------------------
    wall = pd.to_datetime(cal.DateTime.str[:19])  # clock time exactly as recorded, offset label ignored
    cal["has_time"] = wall.dt.strftime("%H:%M:%S") != "00:00:00"
    recorded_ny = (wall - pd.Timedelta(hours=3, minutes=30)).dt.tz_localize("UTC").dt.tz_convert(NY)

    # --- b. release date, then the official time in New York ----------------------------------------------------------
    # placeholder rows: the recorded calendar date is the release date; timed rows: the New York date
    release_date = pd.Series(
        [ny.date() if ht else w.date() for ny, w, ht in zip(recorded_ny, wall, cal.has_time)], index=cal.index
    )
    cal["event_type"] = cal.Event.map(lambda e: EVENT_RULES[e][0])
    rule_time = cal.Event.map(lambda e: EVENT_RULES[e][1])
    cal["release_ny"] = pd.to_datetime(release_date.astype(str) + " " + rule_time).dt.tz_localize(NY)
    cal["release_utc"] = cal.release_ny.dt.tz_convert("UTC")

    # only our analysis window from here on
    cal = cal[(cal.release_utc >= WINDOW_START) & (cal.release_utc < WINDOW_END)].copy()
    n_before_price_filter = cal.event_type.value_counts().to_dict()

    # --- c. test the hypothesis on rows that carry a recorded time (window only) ---------------------------------------------
    timed = cal[cal.has_time]
    agree = recorded_ny[timed.index].dt.strftime("%H:%M") == rule_time[timed.index]
    n_timed, n_agree = len(timed), int(agree.sum())
    cal["time_source"] = "rule_from_official_schedule"
    cal.loc[timed.index[agree.values], "time_source"] = "recorded_and_verified"
    cal.loc[timed.index[~agree.values], "time_source"] = "rule_overrode_recorded"

    # --- d. drop events with no price data at release time ------------------------------------------------------------------
    px = pd.read_csv(RAW_BID, usecols=["timestamp", "open", "close"])
    px.index = pd.to_datetime(px.pop("timestamp"), unit="ms", utc=True)
    px["abs_move"] = (px.close - px.open).abs()
    cal["has_price_bar"] = cal.release_utc.isin(px.index)
    dropped = cal[~cal.has_price_bar]
    cal = cal[cal.has_price_bar].copy()

    # --- e. numbers ----------------------------------------------------------------------------------------------------------------
    for col in ("Actual", "Forecast", "Previous"):
        cal[col.lower()] = cal[col].map(parse_value)
    cal["surprise"] = cal.actual - cal.forecast

    cal = cal.sort_values("release_utc")
    cal.insert(0, "event_id", [f"EVT{i + 1:04d}" for i in range(len(cal))])
    out = cal[["event_id", "event_type", "Event", "release_ny", "release_utc", "time_source",
               "actual", "forecast", "previous", "surprise"]].rename(columns={"Event": "event_name"})
    out.to_csv(OUT, index=False)

    say(f"events in window before price check: {n_before_price_filter}")
    for r in dropped.itertuples():
        say(f"DROPPED (no gold price bar at release time, market closed): {r.event_type} {r.release_ny}")
    say(f"events kept: {len(out)}  by type: {out.event_type.value_counts().to_dict()}")
    say("time_source: " + str(out.time_source.value_counts().to_dict()))
    say(f"window rows with a recorded time: {n_timed}; +03:30 reading matches official NY time: {n_agree}")
    say("")

    # --- f. market check: is gold really moving at the times we assigned? -------------------------------------------------------------
    def reaction_ratio(t: pd.Timestamp) -> float:
        pre = px.abs_move.reindex([t - k * BAR for k in range(1, 13)]).dropna()
        base = pre.mean() if len(pre) >= 6 else float("nan")
        return px.abs_move.get(t, float("nan")) / base if base else float("nan")

    out = out.assign(reaction_ratio=[reaction_ratio(t) for t in out.release_utc])
    med = out.groupby("event_type").reaction_ratio.median().round(1).to_dict()
    say(f"median gold move in the release bar vs the average bar in the prior hour (x): {med}")
    say("")

    # --- tests --------------------------------------------------------------------------------------------------------------------------
    results = []

    def test(name: str, ok: bool, detail: str = "") -> None:
        results.append(ok)
        say(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))

    test("hypothesis: recorded times read as +03:30 match official NY time (2023+, >=95%)",
         n_timed > 0 and n_agree / n_timed >= 0.95, f"{n_agree}/{n_timed}")
    test("no duplicate (event_type, release_utc)", not out.duplicated(["event_type", "release_utc"]).any())
    ny_t = out.release_ny.dt.strftime("%H:%M")
    test("every event sits at its official New York time", bool((ny_t == out.event_name.map(lambda e: EVENT_RULES[e][1])).all()))
    nfp = out[out.event_type == "NFP"]
    test("NFP is released Thursday or Friday", bool(nfp.release_ny.dt.dayofweek.isin([3, 4]).all()),
         str(nfp.release_ny.dt.day_name().value_counts().to_dict()))
    test("NFP is about one per month before the price check (26 to 29)", 26 <= n_before_price_filter.get("NFP", 0) <= 29,
         str(n_before_price_filter.get("NFP", 0)))
    fomc = out[out.event_type == "FOMC_RATE"]
    test("Fed decision is released Tuesday to Thursday", bool(fomc.release_ny.dt.dayofweek.isin([1, 2, 3]).all()),
         str(fomc.release_ny.dt.day_name().value_counts().to_dict()))
    test("every kept event has a gold price bar at its release time", bool(cal.has_price_bar.all()))
    test("actual and forecast are numbers for every event", bool(out[["actual", "forecast"]].notna().all().all()),
         f"missing: {int(out[['actual', 'forecast']].isna().sum().sum())}")
    for etype, ratio in med.items():
        test(f"market check: gold moves >= 2x normal in the release bar ({etype})", ratio >= 2.0, f"{ratio}x")
    say("")
    say(f"{sum(results)}/{len(results)} tests passed")
    REPORT.write_text("\n".join(lines) + "\n")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
