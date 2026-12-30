-- `is_active` and `days_since_seen` are two renderings of one fact, and the
-- app leans on both: it filters lists by the flag and explains the filter with
-- the number ("last seen 3 days ago"). They are computed by two separate
-- expressions in FT_JOB_POSTING, so nothing but this test stops one from being
-- edited without the other — at which point the app would go on calling a
-- posting open while showing, in the same card, that nobody has seen it for
-- six weeks.
--
-- The one exception is a role its employer's board no longer lists, which is
-- closed however recently it was seen (ADR 0017).
--
-- Row-wise, so an empty warehouse passes it vacuously and CI stays honest.

select
    p.job_posting_key,
    p.days_since_seen,
    p.is_active
from {{ ref('FT_JOB_POSTING') }} p
left join {{ ref('FT_JOB_LIFECYCLE') }} l
    on l.source = p.source and l.source_job_id = p.source_job_id
where p.is_active != (
    p.days_since_seen <= {{ var('active_window_days', 7) }} and not coalesce(l.is_closed, false)
)
