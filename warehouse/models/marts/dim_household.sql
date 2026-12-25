select h.household_key, d.* except(household_key, release_id, source_record_ordinal),
       d.household_key is not null as has_demographics
from (select distinct household_key from {{ ref('stg_transactions') }}) h
left join {{ ref('stg_household_demographics') }} d using(household_key)
