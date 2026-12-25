select
    `PRODUCT_ID` as product_id,
    `STORE_ID` as store_id,
    `WEEK_NO` as week_no,
    `display` as display_code,
    `mailer` as mailer_code,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal
from {{ source('journey_raw', 'causal_data') }}
