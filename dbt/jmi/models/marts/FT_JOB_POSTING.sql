-- Current-state fact: one row per deduplicated canonical posting, joined to its
-- LLM enrichment. The analytical heart of the app + the text-to-SQL agent.

with postings as (
    select * from {{ ref('int_job_postings_deduplicated') }}
),

enrichment as (
    select * from {{ ref('stg_job_enrichment') }}
),

sponsors as (
    select * from {{ ref('stg_recognised_sponsors') }}
),

-- Freshness is measured against the newest observation in the corpus, never
-- against current_date. A posting is "stale" because we stopped seeing it on
-- the board, which is evidence; if ingestion stalls, current_date would flip
-- the whole corpus to stale on a calendar technicality instead.
observed as (
    select max(scraped_at) as corpus_last_seen from postings
)

select
    p.canonical_job_id                                              as job_posting_key,
    p.canonical_job_id,
    p.content_hash,

    -- dimension foreign keys
    {{ dbt_utils.generate_surrogate_key(['p.company_name', 'p.country_code']) }} as company_key,
    {{ dbt_utils.generate_surrogate_key(['p.source']) }}           as source_key,
    cast(p.posted_at as date)                                      as posted_date_key,

    -- degenerate / descriptive
    p.source,
    p.source_job_id,
    p.source_url,
    p.apply_url,
    p.title,
    p.company_name,
    p.country_code,
    p.location_raw,
    p.is_remote_raw,
    p.cluster_size                                                 as source_count,
    p.posted_at,
    p.valid_through,
    p.salary_raw,

    -- What language the ad is *written* in. Deterministic and present on every
    -- row, so the app filters on it instead of the LLM's english_sufficient.
    p.detected_language,
    p.scraped_at                                                   as last_seen_at,

    -- Was this posting still on the board the last time we swept its source?
    -- Boards delete filled roles rather than marking them closed, so
    -- "days since we could still see it" is the only liveness signal there is.
    date_diff('day', p.scraped_at, o.corpus_last_seen)              as days_since_seen,
    -- An employer's own board says it outright: it was read, and the role was gone.
    date_diff('day', p.scraped_at, o.corpus_last_seen)
        <= {{ var('active_window_days', 7) }}
        and not coalesce(lc.is_closed, false)                       as is_active,
    lc.closed_on,

    -- enrichment (normalized)
    e.normalized_role,
    e.role_family,
    e.seniority,
    e.employment_type,
    e.remote_policy,
    e.technologies,

    -- killer feature: LLM visa read (from the posting text)
    e.visa_status,
    e.visa_confidence,
    e.visa_evidence,
    e.visa_reasoning,
    coalesce(e.is_visa_sponsor, false)                            as is_visa_sponsor,
    e.requires_local_language,
    e.working_languages,
    e.english_sufficient,
    e.relocation_support,
    e.enrichment_confidence,
    (e.content_hash is not null)                                  as is_enriched,

    -- enrichment provenance: which model/prompt produced the read, and when —
    -- the app's detail view shows this so every LLM claim is attributable
    e.model                                                       as enrichment_model,
    e.prompt_version                                              as enrichment_prompt_version,
    e.enriched_at,

    -- killer feature: deterministic IND recognised-sponsor cross-reference
    -- (the company is legally authorised to sponsor a NL work visa)
    (s.company_norm is not null)                                  as is_recognised_sponsor,
    s.kvk_number                                                  as sponsor_kvk,

    -- Is this a data/analytics/ML role? A flag, not a filter: the row stays
    -- queryable so trends over the whole corpus remain answerable, and the app
    -- decides where relevance matters (browsing) and where it does not (history).
    {{ jmi_is_target_role('p.title') }}                            as is_target_role
from postings p
cross join observed o
left join {{ ref('FT_JOB_LIFECYCLE') }} lc
    on lc.source = p.source and lc.source_job_id = p.source_job_id
left join enrichment e on p.content_hash = e.content_hash
left join sponsors s on {{ jmi_normalize_company('p.company_name') }} = s.company_norm
