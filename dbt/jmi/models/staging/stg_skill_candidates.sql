-- Names the LLM gave that the skill list does not know, commonest first. The
-- review queue for the `skill_aliases` seed: add a real skill there, or give it
-- match `ignored` when it is a field or a word everybody uses.

with named as (
    select
        lower(trim({{ jmi_words('technology') }})) as term,
        any_value(technology) as example,
        count(distinct content_hash) as adverts
    from (
        select content_hash, unnest(technologies) as technology
        from {{ ref('stg_job_enrichment') }}
    )
    group by 1
)

select n.term, n.example, n.adverts
from named n
where n.term <> ''
  -- "Apache Airflow" is known: it contains a name that is on the list.
  and not exists (
      select 1
      from {{ ref('skill_aliases') }} a
      where case
          when a.match = 'any case'
              then contains(' ' || n.term || ' ', lower({{ jmi_words('a.alias') }}))
          else n.term = lower(trim({{ jmi_words('a.alias') }}))
      end
  )
