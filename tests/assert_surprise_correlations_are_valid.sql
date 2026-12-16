-- Returns correlations outside -1 to 1, or a correlation given for an event type
-- with too few different surprise values (fewer than 5).
select event_type
from {{ ref('rpt_surprise_correlation') }}
where abs(size_vs_range) > 1 or abs(direction_vs_release_move) > 1 or abs(direction_vs_move_30m) > 1
   or (distinct_surprises < 5 and size_vs_range is not null)
