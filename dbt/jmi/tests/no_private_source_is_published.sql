-- The rule of ADR 0014, checked on what the public app and its demo sample read.

select 'FT_JOB_POSTING' as model, source
from {{ ref('FT_JOB_POSTING') }}
where {{ jmi_is_private_source('source') }}

union all

select 'FT_JOB_SNAPSHOT_DAILY', source
from {{ ref('FT_JOB_SNAPSHOT_DAILY') }}
where {{ jmi_is_private_source('source') }}

union all

select 'DT_SOURCE', source
from {{ ref('DT_SOURCE') }}
where {{ jmi_is_private_source('source') }}
