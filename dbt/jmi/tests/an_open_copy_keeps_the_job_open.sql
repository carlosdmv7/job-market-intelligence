-- If any copy of a job is still on a board, the job is open.
--
-- The deduplicated row stands for every copy, so its last sighting has to be
-- the latest one of the whole cluster. When it was not, 538 open roles were
-- served as closed and every other test passed.

with clusters as (
    select
        {{ jmi_canonical_key('p.company_name', 'p.title', 'p.country_code') }} as canonical_job_id,
        max(cast(greatest(scraped_at, coalesce(l.last_seen_at, scraped_at)) as date)) as last_seen_date
    from (
        select *
        from {{ ref('stg_job_postings') }}
        qualify row_number() over (
            partition by source, source_job_id order by scraped_at desc
        ) = 1
    ) p
    left join {{ ref('int_job_lifecycle') }} l
        on l.source = p.source and l.source_job_id = p.source_job_id
    group by 1
)

select d.canonical_job_id, d.last_seen_at, c.last_seen_date
from {{ ref('int_job_postings_deduplicated') }} d
join clusters c using (canonical_job_id)
where cast(d.last_seen_at as date) <> c.last_seen_date
