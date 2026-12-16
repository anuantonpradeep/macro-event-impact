-- One row per slot: what a normal bar looks like at this clock time and offset.
select
    release_clock_ny,
    bar_offset,
    count(*)             as baseline_bars,
    median(bar_range)    as median_range,
    avg(bar_range)       as mean_range,
    median(spread)       as median_spread,
    avg(spread)          as mean_spread
from {{ ref('int_baseline_bars') }}
group by release_clock_ny, bar_offset
