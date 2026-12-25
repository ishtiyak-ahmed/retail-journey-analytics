select
    `COUPON_UPC` as coupon_upc,
    `PRODUCT_ID` as product_id,
    `CAMPAIGN` as campaign,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal
from {{ source('journey_raw', 'coupon') }}
