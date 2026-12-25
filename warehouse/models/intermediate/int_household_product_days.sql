select household_key,day,product_id,
       logical_or(abs(coupon_disc)>cast('0.000001' as bignumeric)) as coupon_discount_recorded
from {{ ref('stg_transactions') }}
group by household_key,day,product_id
