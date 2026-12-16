-- One row per event type and surprise group: how gold reacted when data came in
-- below, in line with, or above the forecast.

select
    event_type,
    surprise_group,
    count(*)                                  as events,
    median(release_range_ratio)               as median_range_ratio,
    median(release_move)                      as median_release_move,
    median(move_30m)                          as median_move_30m,
    avg((release_move > 0)::int)              as share_gold_up_release_bar,
    avg((move_30m > 0)::int)                  as share_gold_up_30m
from {{ ref('fct_event_surprise') }}
group by event_type, surprise_group
