-- raw.raw_board_read — mirrors jmi_core.schema.raw.BoardRead
--
-- Grain: one successful read of one employer's job board. Append-only.
-- A job that disappears is only known to be closed when its board was read and
-- did not list it. A board that failed that day has no row here, so its jobs
-- are left as they were (ADR 0017).

CREATE TABLE IF NOT EXISTS raw.raw_board_read (
    source            VARCHAR       NOT NULL,
    board             VARCHAR       NOT NULL,  -- the part of source_job_id before the job, e.g. ashby:alan
    ingestion_run_id  VARCHAR,
    read_at           TIMESTAMPTZ   NOT NULL,
    listed_job_ids    VARCHAR[]     NOT NULL,  -- source_job_id of every data role it listed in our markets
    schema_version    VARCHAR       NOT NULL,
    _loaded_at        TIMESTAMPTZ   NOT NULL DEFAULT now()
);
