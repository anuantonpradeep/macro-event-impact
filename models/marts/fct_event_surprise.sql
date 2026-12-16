-- One row per event: the surprise next to how gold reacted.
-- release_move is the change in mid price over the release bar (USD, positive = gold up).
-- move_30m is the change from the release bar open to the close of bar +5, the first 30 minutes.

with moves as (
    select
        event_id,
        max(case when bar_offset = 0 then mid_open  end) as open_0,
        max(case when bar_offset = 0 then mid_close end) as close_0,
        max(case when bar_offset = 5 then mid_close end) as close_5
    from {{ ref('int_event_windows') }}
    group by event_id
),

release_bar as (
    select event_id, range_ratio
    from {{ ref('fct_event_impact') }}
    where bar_offset = 0
)

select
    e.event_id,
    e.event_type,
    e.release_utc,
    e.actual,
    e.forecast,
    e.surprise,
    abs(e.surprise) as abs_surprise,

    -- floating point noise (-0.1 vs -0.10000000000000003) is ignored when grouping
    case
        when abs(e.surprise) < 1e-9 then 'in line'
        when e.surprise > 0         then 'above forecast'
        else                             'below forecast'
    end as surprise_group,

    r.range_ratio as release_range_ratio,
    m.close_0 - m.open_0 as release_move,
    m.close_5 - m.open_0 as move_30m

from {{ ref('stg_events') }} as e
inner join moves as m on m.event_id = e.event_id
inner join release_bar as r on r.event_id = e.event_id
