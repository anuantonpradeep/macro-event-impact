-- Spearman rank correlation per event type, between the surprise and gold's reaction.
-- Ranks are used so one extreme event (for example NFP +324k) cannot dominate.
-- Ties get the average rank, and surprises are rounded to 6 decimals only to remove floating point noise.
-- A correlation is only given when there are at least 5 different surprise values.

with values_ as (
    select
        event_type,
        round(abs_surprise, 6) as abs_s,
        round(surprise, 6)     as s,
        release_range_ratio    as range_ratio,
        release_move,
        move_30m
    from {{ ref('fct_event_surprise') }}
),

ranked as (
    select
        event_type,
        rank() over (partition by event_type order by abs_s)       + (count(*) over (partition by event_type, abs_s) - 1) / 2.0 as r_abs_s,
        rank() over (partition by event_type order by s)           + (count(*) over (partition by event_type, s) - 1) / 2.0 as r_s,
        rank() over (partition by event_type order by range_ratio) + (count(*) over (partition by event_type, range_ratio) - 1) / 2.0 as r_range_ratio,
        rank() over (partition by event_type order by release_move) + (count(*) over (partition by event_type, release_move) - 1) / 2.0 as r_release_move,
        rank() over (partition by event_type order by move_30m)    + (count(*) over (partition by event_type, move_30m) - 1) / 2.0 as r_move_30m,
        s
    from values_
)

select
    event_type,
    count(*)             as events,
    count(distinct s)    as distinct_surprises,
    case when count(distinct s) >= 5 then corr(r_abs_s, r_range_ratio)  end as size_vs_range,
    case when count(distinct s) >= 5 then corr(r_s, r_release_move)     end as direction_vs_release_move,
    case when count(distinct s) >= 5 then corr(r_s, r_move_30m)         end as direction_vs_move_30m
from ranked
group by event_type
