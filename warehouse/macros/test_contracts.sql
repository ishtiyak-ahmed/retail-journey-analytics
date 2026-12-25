{% test unique_grain(model, columns) %}
select {{ columns | join(', ') }},count(*) n
from {{ model }}
group by {{ columns | join(', ') }} having count(*)>1
{% endtest %}
{% test expected_rows(model, expected) %}
select count(*) observed from {{ model }} having count(*) != {{ expected }}
{% endtest %}
