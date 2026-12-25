select distinct household_key,day from {{ ref('stg_transactions') }}
