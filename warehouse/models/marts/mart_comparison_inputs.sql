with paired as (
 select category_id,
        sum(if(entry_day_discounted,entries,0)) discounted_entries,
        sum(if(not entry_day_discounted,entries,0)) nondiscounted_entries,
        sum(if(entry_day_discounted,repeat_60_events,0)) discounted_repeat_60_events,
        sum(if(not entry_day_discounted,repeat_60_events,0)) nondiscounted_repeat_60_events
 from {{ ref('mart_category_repeat_rates') }} group by category_id
), supported as (
 select * from paired where discounted_entries>=30 and nondiscounted_entries>=30
)
select *,safe_divide(discounted_entries+nondiscounted_entries,
       sum(discounted_entries+nondiscounted_entries) over()) pooled_category_weight,
       '1.0.0-rc2' protocol_version
from supported
