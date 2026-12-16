-- The impact table must have exactly the rows of the event windows (one per event per bar,
-- unique), and the report must have one row per event type and offset.
-- Returns a row for each problem found.
select 'impact rows differ from event window rows' as problem
from (
    select (select count(*) from {{ ref('fct_event_impact') }}) as impact_rows,
           (select count(*) from {{ ref('int_event_windows') }}) as window_rows
)
where impact_rows != window_rows

union all

select 'duplicate event and bar in impact table'
from {{ ref('fct_event_impact') }}
group by event_id, bar_offset
having count(*) > 1

union all

select 'report is not 3 event types x 9 offsets'
from (select count(*) as report_rows from {{ ref('rpt_impact_by_event_type') }})
where report_rows != 27
