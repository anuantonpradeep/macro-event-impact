-- Returns impact rows where a range or spread ratio is zero or negative,
-- which would mean a bad baseline or a bad price row.
select event_id, bar_offset, range_ratio, spread_ratio
from {{ ref('fct_event_impact') }}
where range_ratio <= 0 or spread_ratio <= 0
