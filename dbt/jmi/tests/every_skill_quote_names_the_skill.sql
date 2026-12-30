-- The quote is what makes a skill believable, so it has to contain the name.

select canonical_job_id, skill_key, matched_alias, quote
from {{ ref('FT_JOB_SKILL') }}
where not contains(
    lower({{ jmi_words('quote') }}),
    lower({{ jmi_words('matched_alias') }})
)
