-- If any copy of a job is still on a board, the job is open.
--
-- The deduplicated row stands for every copy, so its last sighting has to be
-- the latest one of the whole cluster. When it was not, 538 open roles were
-- served as closed and every other test passed.

with clusters as (
    select
        {{ jmi_canonical_key('company_name', 'title', 'country_code') }} as canonical_job_id,
        max(scraped_date) as last_seen_date
    from (
        select *
        from {{ ref('stg_job_postings') }}
        where not {{ jmi_is_private_source('source') }}
        qualify row_number() over (
            partition by source, source_job_id order by scraped_at desc
        ) = 1
    )
    group by 1
)

select d.canonical_job_id, d.scraped_date, c.last_seen_date
from {{ ref('int_job_postings_deduplicated') }} d
join clusters c using (canonical_job_id)
where d.scraped_date <> c.last_seen_date
