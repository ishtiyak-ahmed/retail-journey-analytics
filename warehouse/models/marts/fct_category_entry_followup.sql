{{ config(materialized='table') }}
with sequenced as (
 select *,row_number() over w entry_rank,
        lead(study_day) over w next_category_day,
        lead(entry_day_discounted) over w next_day_discounted,
        min(if(not entry_day_discounted,study_day,null)) over (
          partition by household_key,category_id order by study_day
          range between 1 following and 60 following
        ) any_nondiscounted_repeat_day_60
 from {{ ref('int_category_purchase_days') }}
 window w as (partition by household_key,category_id order by study_day)
), eligible as (
 select s.* except(entry_rank),h.first_observed_day,
        s.study_day-h.first_observed_day household_history_days,
        coalesce(next_category_day<=study_day+30,false) repeat_30,
        coalesce(next_category_day<=study_day+60,false) repeat_60,
        coalesce(next_category_day<=study_day+60 and not next_day_discounted,false) next_nondiscounted_repeat_60,
        any_nondiscounted_repeat_day_60 is not null as any_nondiscounted_repeat_60,
        div(study_day-1,90)+1 entry_period_block
 from sequenced s join {{ ref('int_household_history') }} h using(household_key)
 where s.entry_rank=1 and s.study_day>90 and s.study_day<=651
   and s.study_day-h.first_observed_day>=30
)
select e.*,count(a.day) prior_90_active_days,'1.0.0-rc2' protocol_version
from eligible e
left join {{ ref('int_household_active_days') }} a
  on a.household_key=e.household_key and a.day between e.study_day-90 and e.study_day-1
group by all
