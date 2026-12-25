-- View: avoids a second 36.8M-state lifetime storage allocation.
select product_id,store_id,week_no,count(*) source_state_rows,
       count(distinct to_json_string(struct(display_code,mailer_code))) distinct_state_combinations,
       array_agg(distinct display_code order by display_code) display_codes,
       array_agg(distinct mailer_code order by mailer_code) mailer_codes,
       countif(display_code!='0')>0 has_display,
       countif(mailer_code!='0')>0 has_mailer
from {{ ref('stg_promotion_states') }}
group by product_id,store_id,week_no
