-- Returns baseline bars that should have been excluded:
-- bars inside an event window, flat bars, or bars on a weekend.
select b.ts_utc
from {{ ref('int_baseline_bars') }} as b
left join {{ ref('stg_prices') }} as p using (ts_utc)
where b.ts_utc in (select ts_utc from {{ ref('int_event_windows') }})
   or p.is_flat_bar
   or dayofweek(b.baseline_date_ny) in (0, 6)
