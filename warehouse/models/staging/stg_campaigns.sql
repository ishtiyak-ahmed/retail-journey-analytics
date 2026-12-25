select
    `DESCRIPTION` as campaign_type,
    `CAMPAIGN` as campaign,
    `START_DAY` as start_day,
    `END_DAY` as end_day,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal
from {{ source('journey_raw', 'campaign_desc') }}
