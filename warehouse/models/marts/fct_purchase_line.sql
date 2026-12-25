select t.*,p.category_id,p.primary_include,p.exclusion_reason,p.department_collision,
       r.product_id is not null as promotion_state_observed,
       r.display_codes,r.mailer_codes,r.source_state_rows,
       case when r.product_id is not null then r.has_display end as promotion_display_recorded,
       case when r.product_id is not null then r.has_mailer end as promotion_mailer_recorded
from {{ ref('stg_transactions') }} t
left join {{ ref('dim_product') }} p on t.product_id=p.product_id
left join {{ ref('int_promotion_states_resolved') }} r
  on t.product_id=r.product_id and t.store_id=r.store_id and t.week_no=r.week_no
