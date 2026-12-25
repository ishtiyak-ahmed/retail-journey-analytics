select 'source_rows_transaction_data' check_name,count(*) observed_count from {{ ref('stg_transactions') }}
union all
select 'source_rows_product' check_name,count(*) observed_count from {{ ref('stg_products') }}
union all
select 'source_rows_campaign_desc' check_name,count(*) observed_count from {{ ref('stg_campaigns') }}
union all
select 'source_rows_campaign_table' check_name,count(*) observed_count from {{ ref('stg_campaign_households') }}
union all
select 'source_rows_coupon' check_name,count(*) observed_count from {{ ref('stg_coupon_eligibility') }}
union all
select 'source_rows_coupon_redempt' check_name,count(*) observed_count from {{ ref('stg_coupon_redemptions') }}
union all
select 'source_rows_hh_demographic' check_name,count(*) observed_count from {{ ref('stg_household_demographics') }}
union all
select 'source_rows_causal_data' check_name,count(*) observed_count from {{ ref('stg_promotion_states') }}
union all
select 'cohort_entries',count(*) from {{ ref('fct_category_entry_followup') }}
union all
select 'supported_categories',count(*) from {{ ref('mart_comparison_inputs') }}
union all
select 'promotion_multistate_keys',countif(source_state_rows>1) from {{ ref('int_promotion_states_resolved') }}
union all
select 'redemptions_no_same_day_candidate',countif(candidate_product_count=0) from {{ ref('fct_coupon_redemption_event') }}
union all
select 'purchase_lines_unknown_promotion',countif(not promotion_state_observed) from {{ ref('fct_purchase_line') }}
