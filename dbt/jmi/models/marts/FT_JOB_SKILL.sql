-- The skills each data role names: one row per role and skill (ADR 0015).
--
-- A skill is here only when the advert's own words name it, so every row has a
-- quote and no model is trusted for the fact. The list of names is the
-- `skill_aliases` seed. A few are also ordinary words or letters ("Go", "R"):
-- those count only when the LLM read them as a skill too, so they are missing
-- from adverts it has not read yet.

with roles as (
    select
        p.canonical_job_id,
        t.content_hash,
        t.advert_text,
        t.words,
        t.words_lower
    from {{ ref('int_job_postings_deduplicated') }} p
    join {{ ref('int_job_texts') }} t using (content_hash)
),

aliases as (
    select
        alias,
        skill_key,
        match,
        {{ jmi_words('alias') }}        as alias_words,
        lower({{ jmi_words('alias') }}) as alias_words_lower
    from {{ ref('skill_aliases') }}
    where match <> 'ignored'
),

-- What the LLM named, brought to the same skills through the same aliases.
read_by_model as (
    select distinct e.content_hash, a.skill_key
    from (
        select content_hash, unnest(technologies) as technology
        from {{ ref('stg_job_enrichment') }}
    ) e
    join aliases a on {{ jmi_names_skill('e.technology', 'a') }}
),

-- Whether each skill is a must or a plus, for the adverts the LLM was asked.
need_by_model as (
    select e.content_hash, a.skill_key, min(e.need_rank) as need_rank
    from (
        select content_hash, 1 as need_rank, unnest(required_skills) as skill_name
        from {{ ref('stg_job_enrichment') }}
        union all
        select content_hash, 2 as need_rank, unnest(nice_to_have_skills) as skill_name
        from {{ ref('stg_job_enrichment') }}
    ) e
    join aliases a on {{ jmi_names_skill('e.skill_name', 'a') }}
    group by 1, 2
),

named as (
    select r.canonical_job_id, r.content_hash, r.advert_text, a.skill_key, a.alias, a.match
    from roles r
    join aliases a
        on a.match = 'any case' and contains(r.words_lower, a.alias_words_lower)
    union all
    select r.canonical_job_id, r.content_hash, r.advert_text, a.skill_key, a.alias, a.match
    from roles r
    join aliases a
        on a.match <> 'any case' and contains(r.words, a.alias_words)
),

-- One alias per skill: the longest is the most specific, so it makes the quote.
chosen as (
    select
        n.*,
        m.skill_key is not null as is_named_by_model
    from named n
    left join read_by_model m
        on m.content_hash = n.content_hash and m.skill_key = n.skill_key
    where n.match <> 'needs llm' or m.skill_key is not null
    qualify row_number() over (
        partition by n.canonical_job_id, n.skill_key
        order by length(n.alias) desc, n.alias
    ) = 1
),

-- Where the name is in the text, found with the sign on each side of it, so that
-- "java" does not point into "javascript".
located as (
    select
        *,
        regexp_extract(
            -- The added space gives a name at the very end a sign after it too.
            advert_text || ' ',
            case when match = 'any case' then '(?i)' else '' end
            || '(?:^|[^\p{L}\p{N}+#])'
            || replace(replace(trim({{ jmi_words('alias') }}), '+', '\+'), ' ', '[^\p{L}\p{N}+#]+')
            || '(?:[^\p{L}\p{N}+#]|$)'
        ) as found
    from chosen
),

windowed as (
    select
        *,
        strpos(advert_text || ' ', found) as found_at,
        greatest(strpos(advert_text || ' ', found) - 80, 1) as quote_from
    from located
)

select
    {{ dbt_utils.generate_surrogate_key(['w.canonical_job_id', 'w.skill_key']) }} as job_skill_key,
    w.canonical_job_id,
    w.content_hash,
    w.skill_key,
    w.alias as matched_alias,
    -- About 80 characters either side. The words cut at the ends are dropped from
    -- each side on its own, so the name itself always stays.
    trim(
        regexp_replace(
            substr(advert_text, quote_from, found_at - quote_from),
            case when quote_from > 1 then '^\S*\s' else '^' end, ''
        )
        || found
        || regexp_replace(
            substr(advert_text, found_at + length(found), 80),
            case when found_at + length(found) + 80 <= length(advert_text) then '\s\S*$' else '$' end, ''
        )
    ) as quote,
    is_named_by_model,
    -- "mentioned" is a skill the advert names and the LLM put in neither list:
    -- often the company's own story, sometimes a skill it left out. So it is not
    -- "not needed", and null is not yet classified.
    case
        when n.need_rank = 1 then 'required'
        when n.need_rank = 2 then 'nice to have'
        when e.required_skills is not null
            and w.found_at + length(w.found) <= {{ var('advert_chars_read') }} then 'mentioned'
    end as need
from windowed w
left join need_by_model n
    on n.content_hash = w.content_hash and n.skill_key = w.skill_key
left join {{ ref('stg_job_enrichment') }} e on e.content_hash = w.content_hash
