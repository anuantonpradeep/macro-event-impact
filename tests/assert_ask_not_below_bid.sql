-- returns the bars where ask is below bid; the test passes when there are none
select ts_utc
from {{ ref('stg_prices') }}
where ask_open  < bid_open
   or ask_high  < bid_high
   or ask_low   < bid_low
   or ask_close < bid_close
