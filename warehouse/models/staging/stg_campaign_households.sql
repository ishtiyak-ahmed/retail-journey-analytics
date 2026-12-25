select
    `DESCRIPTION` as campaign_type,
    `household_key` as household_key,
    `CAMPAIGN` as campaign,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal
from {{ source('journey_raw', 'campaign_table') }}
