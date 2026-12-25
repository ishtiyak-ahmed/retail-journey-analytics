select r.release_id,r.source_record_ordinal,p.product_id,
       p.coupon_discount_recorded
from {{ ref('stg_coupon_redemptions') }} r
join {{ ref('int_coupon_eligibility_bridge') }} e
  on r.coupon_upc=e.coupon_upc and r.campaign=e.campaign
join {{ ref('int_household_product_days') }} p
  on p.household_key=r.household_key and p.day=r.day and p.product_id=e.product_id
