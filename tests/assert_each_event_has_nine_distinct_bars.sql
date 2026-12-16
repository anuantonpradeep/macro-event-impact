-- Returns events that do not have exactly 9 rows, one per bar offset from -2 to 6.
select event_id, count(*) as bars, count(distinct bar_offset) as distinct_offsets
from {{ ref('int_event_windows') }}
group by event_id
having count(*) != 9 or count(distinct bar_offset) != 9
