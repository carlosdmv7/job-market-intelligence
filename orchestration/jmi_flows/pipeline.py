"""Pure pipeline logic (no Prefect).

Keeping the work in plain functions means it's unit-testable without a Prefect
runtime; the @flow wrappers in ``ingest.py`` / ``enrich.py`` are thin shells
around these.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from jmi_core.logging import get_logger
from jmi_core.settings import Settings, get_settings
from jmi_core.warehouse import Warehouse

if TYPE_CHECKING:
    from jmi_scrapers.base import BaseScraper

log = get_logger(__name__)


def ingest_source(
    source: str,
    *,
    settings: Settings | None = None,
    warehouse: Warehouse | None = None,
    scraper: BaseScraper | None = None,
    limit: int | None = None,
    run_id: str | None = None,
    country: str | None = None,
) -> int:
    """Scrape one source and append observations to raw.raw_job_postings.

    Dependencies are injectable so the flow can be tested with a fake scraper
    and a local DuckDB warehouse. ``country`` is forwarded to per-country
    scrapers (Adzuna); passing it to a single-market source fails loudly
    rather than silently ingesting the wrong corpus.
    """
    settings = settings or get_settings()
    run_id = run_id or str(uuid.uuid4())

    if scraper is None:
        from jmi_scrapers.registry import get_scraper

        kwargs: dict[str, Any] = {"run_id": run_id}
        if country:
            kwargs["country"] = country
        scraper = get_scraper(source, settings, **kwargs)
    limit = limit or scraper.default_limit or settings.scrape_max_postings

    owns_wh = warehouse is None
    wh = warehouse or Warehouse(
        settings.duckdb_database, motherduck_token=settings.motherduck_token
    )
    try:
        postings = list(scraper.scrape(limit))
        inserted = wh.insert_postings(postings)
        # After the postings: a read stored without its new roles would say they
        # were listed on a day that has no row for them.
        boards = wh.insert_board_reads(getattr(scraper, "board_reads", []))
        log.info(
            "ingest.done",
            source=source,
            country=country,
            scraped=len(postings),
            inserted=inserted,
            boards=boards,
            run_id=run_id,
        )
        return inserted
    finally:
        if owns_wh:
            wh.close()


def enrich_pending(
    *,
    settings: Settings | None = None,
    warehouse: Warehouse | None = None,
    classifier: Any | None = None,
    limit: int | None = None,
) -> int:
    """Classify postings with no enrichment, or an outdated one, and upsert the results."""
    settings = settings or get_settings()
    limit = limit or settings.enrichment_batch_size

    if classifier is None:
        from jmi_enrichment.classifier import JobClassifier

        classifier = JobClassifier(settings)

    owns_wh = warehouse is None
    wh = warehouse or Warehouse(
        settings.duckdb_database, motherduck_token=settings.motherduck_token
    )
    try:
        pending = wh.fetch_postings_needing_enrichment(
            limit, prompt_version=classifier.prompt_version
        )
        if not pending:
            log.info("enrich.nothing_pending")
            return 0
        # Upsert in small chunks so an interrupted batch (laptop suspend, CI
        # timeout, quota exhaustion mid-run) keeps everything classified so
        # far — LLM minutes are the scarce resource here, never re-spend them.
        chunk_size = 10
        upserted = 0
        chunk: list[Any] = []
        for enrichment in classifier.classify_many(pending):
            chunk.append(enrichment)
            if len(chunk) >= chunk_size:
                upserted += wh.upsert_enrichments(chunk)
                log.info("enrich.progress", upserted=upserted, pending=len(pending))
                chunk = []
        if chunk:
            upserted += wh.upsert_enrichments(chunk)
        log.info("enrich.done", pending=len(pending), enriched=upserted)
        return upserted
    finally:
        if owns_wh:
            wh.close()
