-- Four readings of the spread inside each 5-minute bar, compared with a normal day.
--   open     ask open minus bid open (the start of the bar)
--   at_high  ask high minus bid high
--   at_low   ask low minus bid low
--   close    ask close minus bid close
-- The bid high and the ask high may not happen at the same instant, so at_high and
-- at_low are indications of the spread near the extremes, not exact spreads.

with readings as (
    select ts_utc, 'open' as reading, ask_open - bid_open as spread from {{ ref('stg_prices') }}
    union all
    select ts_utc, 'at_high', ask_high - bid_high from {{ ref('stg_prices') }}
    union all
    select ts_utc, 'at_low', ask_low - bid_low from {{ ref('stg_prices') }}
    union all
    select ts_utc, 'close', ask_close - bid_close from {{ ref('stg_prices') }}
),

event_side as (
    select
        e.event_type,
        cast(e.release_ny as time) as release_clock_ny,
        w.event_id,
        w.bar_offset,
        r.reading,
        r.spread
    from {{ ref('int_event_windows') }} as w
    inner join {{ ref('stg_events') }} as e on e.event_id = w.event_id
    inner join readings as r on r.ts_utc = w.ts_utc
),

baseline_side as (
    select
        b.release_clock_ny,
        b.bar_offset,
        r.reading,
        median(r.spread) as baseline_spread
    from {{ ref('int_baseline_bars') }} as b
    inner join readings as r on r.ts_utc = b.ts_utc
    group by b.release_clock_ny, b.bar_offset, r.reading
)

select
    ev.event_type,
    ev.bar_offset,
    ev.reading,
    count(distinct ev.event_id)               as events,
    median(ev.spread)                         as median_spread,
    min(bl.baseline_spread)                   as baseline_spread,
    median(ev.spread) / min(bl.baseline_spread) as spread_ratio
from event_side as ev
inner join baseline_side as bl
    on bl.release_clock_ny = ev.release_clock_ny
   and bl.bar_offset = ev.bar_offset
   and bl.reading = ev.reading
group by ev.event_type, ev.bar_offset, ev.reading
