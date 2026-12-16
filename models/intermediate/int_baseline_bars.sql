-- Normal-day bars at the same New York clock time as the event windows.
-- A "slot" is a release clock time plus a bar offset, for example 08:30 with offset -2 means 08:20.
-- Bars inside any event window and flat bars are left out.

with release_clock_times as (
    select distinct cast(release_ny as time) as release_clock_ny
    from {{ ref('stg_events') }}
),

offsets as (
    select unnest(range(-2, 7)) as bar_offset
),

slots as (
    select
        release_clock_ny,
        bar_offset,
        release_clock_ny + bar_offset * interval 5 minute as slot_time_ny
    from release_clock_times
    cross join offsets
),

bars as (
    select
        ts_utc,
        (ts_utc at time zone 'UTC') at time zone 'America/New_York' as ts_ny,
        mid_high - mid_low as bar_range,
        spread
    from {{ ref('stg_prices') }}
    where not is_flat_bar
      and ts_utc not in (select ts_utc from {{ ref('int_event_windows') }})
)

select
    slots.release_clock_ny,
    slots.bar_offset,
    bars.ts_utc,
    cast(bars.ts_ny as date) as baseline_date_ny,
    bars.bar_range,
    bars.spread
from bars
inner join slots
    on cast(bars.ts_ny as time) = slots.slot_time_ny

-- US weekly jobless claims come out every Thursday at 08:30, which makes those bars
-- busier than a normal day. Thursdays are left out of the 08:30 baseline only.
where not (slots.release_clock_ny = time '08:30:00' and dayofweek(bars.ts_ny) = 4)
