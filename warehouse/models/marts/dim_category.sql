select category_id, any_value(category_label) category_label,
       any_value(source_commodity_desc) source_commodity_desc,
       logical_and(primary_include) primary_include,
       array_agg(distinct source_department order by source_department) source_departments,
       logical_or(department_collision) department_collision
from {{ ref('stg_category_mapping') }}
group by category_id
