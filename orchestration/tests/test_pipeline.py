"""Offline pipeline tests: fake scraper + fake classifier + local DuckDB.

Exercises the full ingest -> raw -> fetch-pending -> enrich -> upsert loop
without Prefect, Scrapfly, or Anthropic.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

import jmi_core
from jmi_core.schema import (
    BoardRead,
    JobEnrichment,
    JobPosting,
    JobSource,
    Seniority,
    VisaSponsorship,
    VisaSponsorshipStatus,
)
from jmi_core.settings import Settings
from jmi_core.warehouse import Warehouse
from jmi_flows.pipeline import enrich_pending, ingest_source


@pytest.fixture
def wh(tmp_path):
    db = Warehouse(str(tmp_path / "p.duckdb"))
    db.init_schema()
    yield db
    db.close()


class FakeScraper:
    default_limit = None

    def __init__(self, n: int):
        self.n = n

    def scrape(self, limit: int):
        for i in range(min(self.n, limit)):
            yield JobPosting(
                source=JobSource.HONEYPOT,
                source_job_id=f"hp-{i}",
                source_url=f"https://honeypot.io/jobs/{i}",
                scraped_at=datetime.now(UTC),
                title=f"Data Engineer {i}",
                company_name="Acme BV",
                description_raw="We sponsor visas. dbt + Snowflake.",
                country_code="NL",
                schema_version=jmi_core.SCHEMA_VERSION,
            )


class FakeClassifier:
    """Returns a deterministic enrichment for each pending row."""

    prompt_version = "enrich/v1"

    def classify_many(self, postings):
        for p in postings:
            yield JobEnrichment(
                content_hash=p["content_hash"],
                source=JobSource(p["source"]),
                source_job_id=p["source_job_id"],
                enriched_at=datetime.now(UTC),
                model="claude-haiku-4-5",
                prompt_version="enrich/v1",
                schema_version=jmi_core.SCHEMA_VERSION,
                seniority=Seniority.MID,
                technologies=["dbt"],
                visa=VisaSponsorship(status=VisaSponsorshipStatus.EXPLICIT_YES, confidence=0.9),
            )


def test_ingest_then_enrich_end_to_end(wh):
    inserted = ingest_source("honeypot", warehouse=wh, scraper=FakeScraper(3), limit=10)
    assert inserted == 3

    enriched = enrich_pending(
        settings=Settings(), warehouse=wh, classifier=FakeClassifier(), limit=10
    )
    assert enriched == 3
    assert wh.fetch_postings_needing_enrichment() == []

    rows = wh.query(
        "SELECT count(*) AS n FROM raw.raw_job_enrichment WHERE visa_status='explicit_yes'"
    )
    assert rows[0]["n"] == 3


def test_enrich_noop_when_nothing_pending(wh):
    assert enrich_pending(settings=Settings(), warehouse=wh, classifier=FakeClassifier()) == 0


def test_a_source_read_in_full_sets_its_own_limit(wh):
    # Capping an employer's board would make the roles past the cap look closed.
    scraper = FakeScraper(8)
    settings = Settings(JMI_SCRAPE_MAX_POSTINGS=5)
    assert ingest_source("honeypot", settings=settings, warehouse=wh, scraper=scraper) == 5
    scraper.default_limit = 100
    assert ingest_source("honeypot", settings=settings, warehouse=wh, scraper=scraper) == 8


def test_the_boards_that_answered_are_stored_with_what_they_listed(wh):
    scraper = FakeScraper(1)
    scraper.board_reads = [
        BoardRead(
            source=JobSource.ATS,
            board=f"ashby:{board}",
            read_at=datetime.now(UTC),
            listed_job_ids=ids,
            schema_version=jmi_core.SCHEMA_VERSION,
        )
        for board, ids in (("alan", ("ashby:alan:1", "ashby:alan:2")), ("empty", ()))
    ]
    ingest_source("ats", warehouse=wh, scraper=scraper)
    assert wh.query("SELECT board, listed_job_ids FROM raw.raw_board_read ORDER BY board") == [
        {"board": "ashby:alan", "listed_job_ids": ["ashby:alan:1", "ashby:alan:2"]},
        {"board": "ashby:empty", "listed_job_ids": []},
    ]


def test_ingest_respects_limit(wh):
    assert ingest_source("honeypot", warehouse=wh, scraper=FakeScraper(100), limit=5) == 5


def test_ingest_forwards_country_to_registry(wh, monkeypatch):
    captured: dict = {}

    def fake_get_scraper(name, settings, **kwargs):
        captured.update(kwargs, name=name)
        return FakeScraper(1)

    monkeypatch.setattr("jmi_scrapers.registry.get_scraper", fake_get_scraper)
    ingest_source("adzuna", settings=Settings(), warehouse=wh, limit=1, country="de")
    assert captured["name"] == "adzuna"
    assert captured["country"] == "de"

    # No country given -> the kwarg is not forwarded at all (single-market
    # scrapers do not accept it).
    captured.clear()
    ingest_source("remotive", settings=Settings(), warehouse=wh, limit=1)
    assert "country" not in captured
