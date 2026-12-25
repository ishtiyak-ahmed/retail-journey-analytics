select category_id,entry_day_discounted,count(*) entries,
       count(distinct household_key) households,
       countif(repeat_30) repeat_30_events,countif(repeat_60) repeat_60_events,
       countif(next_nondiscounted_repeat_60) next_nondiscounted_repeat_60_events,
       countif(any_nondiscounted_repeat_60) any_nondiscounted_repeat_60_events,
       safe_divide(countif(repeat_30),count(*)) repeat_30_rate,
       safe_divide(countif(repeat_60),count(*)) repeat_60_rate,
       '1.0.0-rc2' protocol_version
from {{ ref('fct_category_entry_followup') }}
group by category_id,entry_day_discounted
