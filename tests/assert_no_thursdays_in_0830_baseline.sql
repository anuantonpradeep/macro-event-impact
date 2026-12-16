-- Returns Thursday bars in the 08:30 baseline. They are excluded because
-- weekly jobless claims are released then.
select ts_utc, baseline_date_ny
from {{ ref('int_baseline_bars') }}
where release_clock_ny = time '08:30:00'
  and dayofweek(baseline_date_ny) = 4
