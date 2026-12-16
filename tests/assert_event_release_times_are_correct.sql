-- Returns events released at the wrong New York clock time.
-- NFP and CPI are released at 08:30, the Fed decision at 14:00.
select event_id, event_type, release_utc, release_ny
from {{ ref('stg_events') }}
where cast(release_ny as time) !=
    case when event_type = 'FOMC_RATE' then time '14:00:00' else time '08:30:00' end
