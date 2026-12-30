-- Cross-source deduplication (the dedup ADR's home).
--   1. collapse the event log to the latest observation per source posting
--   2. assign a deterministic canonical_job_id (company + title + country)
--   3. pick one representative row per canonical cluster: a copy still on a
--      board on the cluster's latest day, then the one with the most text
--
-- Step 3 used to take the copy posted first. When a job was reposted, that was
-- the copy already taken down, and its old scraped_at marked the whole job
-- closed: on 29 Dec 2026, 538 open data roles were hidden that way next to the
-- 812 shown.
-- The embedding-based edge-case pass (near-duplicate titles) plugs in here in
-- Phase 2; today it is purely the deterministic hash.

with postings as (
    select * from {{ ref('stg_job_postings') }}
    -- Everything downstream of here is published (ADR 0014).
    where not {{ jmi_is_private_source('source') }}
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
        *,
        {{ jmi_canonical_key('company_name', 'title', 'country_code') }} as canonical_job_id
    from latest_per_source_posting
),

clustered as (
    select
        *,
        count(*)      over (partition by canonical_job_id) as cluster_size,
        row_number()  over (
            partition by canonical_job_id
            order by
                scraped_date desc,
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
    scraped_date
from clustered
where _cluster_rn = 1
