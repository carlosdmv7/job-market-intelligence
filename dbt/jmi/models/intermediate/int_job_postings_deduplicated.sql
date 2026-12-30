-- Cross-source deduplication (the dedup ADR's home).
--   1. collapse the event log to the latest observation per source posting
--   2. assign a deterministic canonical_job_id (company + title + country)
--   3. pick one representative row per canonical cluster: a copy still on a
--      board on the cluster's latest day, one its board has not taken down
--      before one it has, then the one with the most text
--
-- Step 3 used to take the copy posted first. When a job was reposted, that was
-- the copy already taken down, and its old scraped_at marked the whole job
-- closed: on 29 Dec 2026, 538 open data roles were hidden that way next to the
-- 812 shown.
-- The embedding-based edge-case pass (near-duplicate titles) plugs in here in
-- Phase 2; today it is purely the deterministic hash.

with postings as (
    select * from {{ ref('stg_job_postings') }}
),

latest_per_source_posting as (
    select *
    from (
        select
            *,
            row_number() over (
                partition by source, source_job_id
                order by scraped_at desc
            ) as _rn
        from postings
    )
    where _rn = 1
),

keyed as (
    select
        p.*,
        {{ jmi_canonical_key('p.company_name', 'p.title', 'p.country_code') }} as canonical_job_id,
        -- An employer's board can list a role on a day its text was not stored.
        greatest(p.scraped_at, coalesce(l.last_seen_at, p.scraped_at)) as last_seen_at,
        coalesce(l.is_closed, false) as is_closed,
        l.closed_on
    from latest_per_source_posting p
    left join {{ ref('int_job_lifecycle') }} l
        on l.source = p.source and l.source_job_id = p.source_job_id
),

clustered as (
    select
        *,
        count(*)      over (partition by canonical_job_id) as cluster_size,
        row_number()  over (
            partition by canonical_job_id
            order by
                cast(last_seen_at as date) desc,
                is_closed,
                length(description_raw) desc nulls last,
                -- a fixed order, so two builds of the same data agree
                posted_at asc nulls last, source, source_job_id
        ) as _cluster_rn
    from keyed
)

select
    canonical_job_id,
    cluster_size,
    content_hash,
    source,
    source_job_id,
    source_url,
    apply_url,
    title,
    company_name,
    description_raw,
    detected_language,
    location_raw,
    country_code,
    is_remote_raw,
    posted_at,
    valid_through,
    salary_raw,
    employment_type_raw,
    seniority_raw,
    scraped_at,
    scraped_date,
    last_seen_at,
    is_closed,
    closed_on
from clustered
where _cluster_rn = 1
