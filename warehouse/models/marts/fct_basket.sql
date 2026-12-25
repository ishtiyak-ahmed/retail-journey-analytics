select basket_id,any_value(household_key) household_key,any_value(day) study_day,
       any_value(store_id) store_id,count(*) purchase_lines,
       count(distinct household_key) household_key_count,
       count(distinct day) day_count,count(distinct store_id) store_count,
       sum(sales_value) retailer_receipts,
       sum(retail_disc) retail_disc,sum(coupon_disc) coupon_disc,sum(coupon_match_disc) coupon_match_disc
from {{ ref('stg_transactions') }}
group by basket_id
