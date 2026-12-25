select
    `PRODUCT_ID` as product_id,
    `MANUFACTURER` as manufacturer,
    `DEPARTMENT` as department,
    `BRAND` as brand,
    `COMMODITY_DESC` as commodity_desc,
    `SUB_COMMODITY_DESC` as sub_commodity_desc,
    `CURR_SIZE_OF_PRODUCT` as curr_size_of_product,
    `release_id` as release_id,
    `source_record_ordinal` as source_record_ordinal,
    `dq_blank_category` as dq_blank_category,
    `dq_blank_size` as dq_blank_size
from {{ source('journey_raw', 'product') }}
