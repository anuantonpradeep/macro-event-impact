-- The baseline needs 9 offsets for each release clock time, each backed by at least 300 normal bars.
-- Returns a row when that is not true.
select 'wrong number of slots' as problem, count(*) as value
from {{ ref('int_baseline') }}
having count(*) != 2 * 9

union all

select 'slot with too few bars', count(*)
from {{ ref('int_baseline') }}
where baseline_bars < 300
having count(*) > 0
