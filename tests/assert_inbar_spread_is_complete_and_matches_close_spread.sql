-- Returns a row for each problem found:
-- the report must have 3 event types x 9 offsets x 4 readings, and its 'close' reading
-- must equal the close spread already in rpt_impact_by_event_type.
select 'not 3 x 9 x 4 rows' as problem
from (select count(*) as n from {{ ref('rpt_inbar_spread') }})
where n != 108

union all

select 'close reading differs from rpt_impact_by_event_type'
from {{ ref('rpt_inbar_spread') }} as i
inner join {{ ref('rpt_impact_by_event_type') }} as r
    on r.event_type = i.event_type and r.bar_offset = i.bar_offset
where i.reading = 'close'
  and abs(i.median_spread - r.median_spread) > 1e-9
