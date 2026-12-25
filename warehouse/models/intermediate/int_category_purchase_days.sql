{{ config(materialized='table') }}
select t.household_key,p.category_id,t.day study_day,
       logical_or(abs(t.retail_disc)>cast('0.000001' as bignumeric)
               or abs(t.coupon_disc)>cast('0.000001' as bignumeric)
               or abs(t.coupon_match_disc)>cast('0.000001' as bignumeric)) entry_day_discounted,
       count(*) category_line_count,count(distinct t.product_id) category_product_count
from {{ ref('stg_transactions') }} t
join {{ ref('dim_product') }} p on t.product_id=p.product_id
where p.primary_include
group by t.household_key,p.category_id,t.day
