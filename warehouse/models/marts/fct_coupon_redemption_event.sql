with candidates as (
 select release_id,source_record_ordinal,count(*) candidate_product_count,
        logical_or(coupon_discount_recorded) coupon_discount_candidate
 from {{ ref('int_coupon_redemption_candidates') }}
 group by release_id,source_record_ordinal
)
select r.*,coalesce(c.candidate_product_count,0) candidate_product_count,
       coalesce(c.coupon_discount_candidate,false) coupon_discount_candidate,
       case when c.candidate_product_count>1 then 'ambiguous'
            when c.candidate_product_count=1 then 'single_candidate'
            else 'no_same_day_candidate' end candidate_status,
       exists(select 1 from {{ ref('stg_campaign_households') }} h
              where h.household_key=r.household_key and h.campaign=r.campaign) received_campaign,
       exists(select 1 from {{ ref('stg_campaigns') }} d
              where d.campaign=r.campaign and r.day between d.start_day and d.end_day) within_campaign_window,
       exists(select 1 from {{ ref('int_coupon_eligibility_bridge') }} e
              where e.coupon_upc=r.coupon_upc and e.campaign=r.campaign) known_coupon_campaign
from {{ ref('stg_coupon_redemptions') }} r
left join candidates c using(release_id,source_record_ordinal)
