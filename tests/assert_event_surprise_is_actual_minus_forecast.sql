-- Returns events where surprise is not actual - forecast.
-- The tolerance only absorbs floating point noise, not real differences.
select event_id, actual, forecast, surprise
from {{ ref('stg_events') }}
where abs(surprise - (actual - forecast)) > 1e-9
