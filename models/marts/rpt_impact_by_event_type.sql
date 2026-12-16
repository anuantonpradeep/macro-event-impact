-- One row per event type and bar offset: the typical impact across all events of that type.

select
    event_type,
    bar_offset,
    count(*)                    as events,
    median(range_ratio)         as median_range_ratio,
    median(bar_range)           as median_bar_range,
    median(baseline_range)      as median_baseline_range,
    median(spread_change)       as median_spread_change,
    median(spread_ratio)        as median_spread_ratio,
    median(spread)              as median_spread
from {{ ref('fct_event_impact') }}
group by event_type, bar_offset
