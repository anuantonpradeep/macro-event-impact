select
    event_id,
    event_type,
    event_name,
    release_utc,

    -- raw.events.release_ny lost its New York clock time when loaded,
    -- so it is rebuilt here from the UTC time (handles daylight saving)
    (release_utc at time zone 'UTC') at time zone 'America/New_York' as release_ny,

    time_source,
    actual,
    forecast,
    previous,
    surprise

from {{ source('raw', 'events') }}
