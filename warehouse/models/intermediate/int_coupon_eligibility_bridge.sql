select coupon_upc,campaign,product_id,count(*) source_mapping_rows
from {{ ref('stg_coupon_eligibility') }}
group by coupon_upc,campaign,product_id
