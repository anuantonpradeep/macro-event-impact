-- One row per event per bar: how the bar compares with a normal bar at the same time of day.

select
    w.event_id,
    w.event_type,
    w.release_utc,
    w.bar_offset,
    w.ts_utc,

    w.mid_high - w.mid_low as bar_range,
    b.median_range         as baseline_range,
    (w.mid_high - w.mid_low) / b.median_range as range_ratio,

    w.spread,
    b.median_spread        as baseline_spread,
    w.spread - b.median_spread as spread_change,
    w.spread / b.median_spread as spread_ratio

from {{ ref('int_event_windows') }} as w
inner join {{ ref('stg_events') }} as e
    on e.event_id = w.event_id
inner join {{ ref('int_baseline') }} as b
    on b.release_clock_ny = cast(e.release_ny as time)
   and b.bar_offset = w.bar_offset
