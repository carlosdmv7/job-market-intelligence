-- When each role on an employer's own board opened and closed: one row per
-- posting, for the boards that are read in full (ADR 0017). Here and not in the
-- marts because the deduplication needs it to pick the copy that is still open.
--
-- A role is closed when its board answered and no longer listed it. A board that
-- did not answer proves nothing, so its roles stay as they were. Other sources
-- are not here: they send a page of results, and leaving it is not closing.

with reads as (
    select source, board, read_at, listed_job_ids
    from {{ source('raw', 'raw_board_read') }}
),

listings as (
    select source, unnest(listed_job_ids) as source_job_id, read_at
    from reads
),

last_listed as (
    select source, source_job_id, max(read_at) as listed_at
    from listings
    group by 1, 2
),

postings as (
    select
        source,
        source_job_id,
        -- "ashby:alan:123" is job 123 of board "ashby:alan".
        regexp_extract(source_job_id, '^([^:]+:[^:]+):', 1) as board,
        arg_max(content_hash, scraped_at) as content_hash,
        arg_max(title, scraped_at)        as title,
        arg_max(company_name, scraped_at) as company_name,
        arg_max(country_code, scraped_at) as country_code,
        min(posted_at)                    as posted_at,
        min(scraped_at)                   as first_seen_at,
        max(scraped_at)                   as last_seen_at
    from {{ ref('stg_job_postings') }}
    where source in (select distinct source from reads)
    group by 1, 2
),

seen as (
    select
        p.* exclude (last_seen_at),
        -- `least` skips a null, which would pass off the first sighting as the date.
        case when p.posted_at is not null then least(p.posted_at, p.first_seen_at) end as opened_at,
        greatest(p.last_seen_at, coalesce(l.listed_at, p.last_seen_at)) as last_seen_at
    from postings p
    left join last_listed l using (source, source_job_id)
),

-- The first read of the same board after the role was last on it.
missed as (
    select s.source, s.source_job_id, min(r.read_at) as missed_at
    from seen s
    join reads r on r.source = s.source and r.board = s.board and r.read_at > s.last_seen_at
    group by 1, 2
)

select
    {{ dbt_utils.generate_surrogate_key(['s.source', 's.source_job_id']) }} as job_lifecycle_key,
    s.source,
    s.source_job_id,
    s.board,
    s.content_hash,
    {{ dbt_utils.generate_surrogate_key(['s.company_name', 's.country_code']) }} as company_key,
    s.title,
    s.company_name,
    s.country_code,
    -- The board's own date, when it gives one. Some send the date of the last
    -- edit, so it is never later than the day we first saw the role.
    cast(s.opened_at as date)     as opened_on,
    cast(s.first_seen_at as date) as first_seen_on,
    s.last_seen_at,
    cast(s.last_seen_at as date)  as last_seen_on,
    m.missed_at is not null       as is_closed,
    -- Known to the day or two between the last read with it and the first one
    -- without. After a longer gap it is closed, but nobody knows since when.
    case
        when date_diff('day', s.last_seen_at, m.missed_at) <= {{ var('closing_date_max_gap_days') }}
            then cast(m.missed_at as date)
    end as closed_on,
    case
        when date_diff('day', s.last_seen_at, m.missed_at) <= {{ var('closing_date_max_gap_days') }}
            then date_diff('day', s.opened_at, m.missed_at)
    end as days_open
from seen s
left join missed m using (source, source_job_id)
