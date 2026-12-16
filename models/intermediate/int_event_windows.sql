-- One row per event per 5-minute bar, from 2 bars before to 6 bars after the release.
-- bar_offset 0 is the release bar, -1 the bar before it, +1 the bar after it.

select
    e.event_id,
    e.event_type,
    e.release_utc,

    date_diff('minute', e.release_utc, p.ts_utc) // 5 as bar_offset,

    p.ts_utc,
    p.mid_open,
    p.mid_high,
    p.mid_low,
    p.mid_close,
    p.spread,
    p.is_flat_bar

from {{ ref('stg_events') }} as e
inner join {{ ref('stg_prices') }} as p
    on p.ts_utc between e.release_utc - interval 10 minute
                    and e.release_utc + interval 30 minute
