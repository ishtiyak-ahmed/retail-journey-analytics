select p.*, m.category_id, m.primary_include, m.exclusion_reason,
       m.department_collision, m.mapping_version
from {{ ref('stg_products') }} p
left join {{ ref('stg_category_mapping') }} m
  on p.department=m.source_department
 and p.commodity_desc=m.source_commodity_desc
