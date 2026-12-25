select study_day, div(study_day-1,90)+1 as entry_period_block
from unnest(generate_array(1,711)) study_day
