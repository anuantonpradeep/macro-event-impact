-- Returns a row for each problem found:
-- the release-bar range ratio must match fct_event_impact, there must be one row
-- per event, and the group report must add up to all events.
select 'range ratio differs from fct_event_impact' as problem
from {{ ref('fct_event_surprise') }} as s
inner join {{ ref('fct_event_impact') }} as i
    on i.event_id = s.event_id and i.bar_offset = 0
where abs(s.release_range_ratio - i.range_ratio) > 1e-9

union all

select 'not one row per event'
from (select count(*) as n from {{ ref('fct_event_surprise') }})
where n != (select count(*) from {{ ref('stg_events') }})

union all

select 'group report does not add up to all events'
from (select sum(events) as n from {{ ref('rpt_surprise_by_group') }})
where n != (select count(*) from {{ ref('stg_events') }})
