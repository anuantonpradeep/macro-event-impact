with bid as (
    select * from {{ source('raw', 'prices_bid') }}
),

ask as (
    select * from {{ source('raw', 'prices_ask') }}
)

select
    bid.ts_utc,

    bid.open  as bid_open,
    bid.high  as bid_high,
    bid.low   as bid_low,
    bid.close as bid_close,
    ask.open  as ask_open,
    ask.high  as ask_high,
    ask.low   as ask_low,
    ask.close as ask_close,

    -- mid high/low is the average of the bid and ask extremes, an approximation
    -- of the true mid extremes that is fine for 5-minute range comparisons
    (bid.open  + ask.open)  / 2 as mid_open,
    (bid.high  + ask.high)  / 2 as mid_high,
    (bid.low   + ask.low)   / 2 as mid_low,
    (bid.close + ask.close) / 2 as mid_close,

    ask.close - bid.close as spread,

    -- flag only, never drop: the baseline model decides what to exclude
    (bid.open = bid.high and bid.high = bid.low and bid.low = bid.close
     and ask.open = ask.high and ask.high = ask.low and ask.low = ask.close) as is_flat_bar

from bid
inner join ask using (ts_utc)
