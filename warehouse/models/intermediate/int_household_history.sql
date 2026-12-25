select household_key,min(day) first_observed_day
from {{ ref('stg_transactions') }}
group by household_key
