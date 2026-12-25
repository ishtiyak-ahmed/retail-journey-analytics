select
    `classification_1` as classification_1,
    `classification_2` as classification_2,
    `classification_3` as classification_3,
    `HOMEOWNER_DESC` as homeowner_desc,
    `classification_5` as classification_5,
    `classification_4` as classification_4,
    `KID_CATEGORY_DESC` as kid_category_desc,
    `household_key` as household_key,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal
from {{ source('journey_raw', 'hh_demographic') }}
