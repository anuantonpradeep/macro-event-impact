-- Returns events that have no window rows at all.
select e.event_id
from {{ ref('stg_events') }} as e
left join {{ ref('int_event_windows') }} as w using (event_id)
where w.event_id is null
