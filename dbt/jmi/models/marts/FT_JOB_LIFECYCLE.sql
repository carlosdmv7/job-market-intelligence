-- When each role on an employer's own board opened and closed: one row per
-- posting (ADR 0017). The rule is in `int_job_lifecycle`.

select * from {{ ref('int_job_lifecycle') }}
