-- Skill dimension: one row per skill, from the `skills` seed.

select
    skill_key,
    skill,
    category,
    -- A practice ("data modeling") is worth showing, but is not a tool a CV
    -- either has or lacks, so matching and "what to learn next" leave it out.
    category <> 'practice' as is_tool
from {{ ref('skills') }}
