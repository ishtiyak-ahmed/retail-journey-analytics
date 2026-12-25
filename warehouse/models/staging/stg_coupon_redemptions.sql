select
    `household_key` as household_key,
    `DAY` as day,
    `COUPON_UPC` as coupon_upc,
    `CAMPAIGN` as campaign,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal
from {{ source('journey_raw', 'coupon_redempt') }}
