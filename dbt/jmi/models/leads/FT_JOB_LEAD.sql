-- Open data roles from the private sources (ADR 0014), one row per job.
--
-- For personal job search only: nothing public reads this schema. A role that a
-- public source also has open is left out, because that copy has the full advert.

with latest as (
    select
        *,
        {{ jmi_canonical_key('company_name', 'title', 'country_code') }} as canonical_job_id
    from {{ ref('stg_job_postings') }}
    where {{ jmi_is_private_source('source') }}
      and {{ jmi_is_target_role('title') }}
    qualify row_number() over (
        partition by source, source_job_id order by scraped_at desc
    ) = 1
),

-- The newest day of these sources themselves, as FT_JOB_POSTING measures its own.
observed as (
    select max(scraped_at) as corpus_last_seen from latest
)

select
    l.canonical_job_id,
    l.content_hash,
    l.source,
    l.source_job_id,
    l.title,
    l.company_name,
    l.country_code,
    l.location_raw,
    l.is_remote_raw,
    l.salary_raw,
    coalesce(l.apply_url, l.source_url) as url,
    l.posted_at,
    l.scraped_at                        as last_seen_at
from latest l
cross join observed o
where date_diff('day', l.scraped_at, o.corpus_last_seen) <= {{ var('active_window_days', 7) }}
  and not exists (
      select 1
      from {{ ref('FT_JOB_POSTING') }} f
      where f.canonical_job_id = l.canonical_job_id
        and f.is_active
  )
qualify row_number() over (
    partition by l.canonical_job_id
    order by l.scraped_at desc, l.source, l.source_job_id
) = 1
