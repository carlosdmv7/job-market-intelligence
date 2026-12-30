"""The website's data: what becomes public, and when nothing may be published."""

from __future__ import annotations

import json
from datetime import date

import pytest

from jmi_core.warehouse import Warehouse
from jmi_flows.export_site import PUBLIC_SOURCES, build, role_record, write

ROW = {
    "canonical_job_id": "0123456789abcdef",
    "title": "Senior Data Engineer",
    "company_name": "Acme",
    "country_code": "NL",
    "location_raw": "Utrecht",
    "source": "ats",
    "url": "https://acme.example/apply",
    "source_url": "https://acme.example/job",
    "opened_on": date(2026, 12, 1),
    "last_seen_on": date(2026, 12, 30),
    "salary_raw": None,
    "detected_language": "en",
    "is_read": False,
    "seniority": None,
    "employment_type": "unknown",
    "remote_policy": None,
    "is_remote_raw": None,
    "working_languages": None,
}


def test_what_is_not_known_is_left_out_not_written_as_a_value():
    record = role_record(ROW, [])
    assert {"read", "contract", "remote", "languages", "pay", "skills"}.isdisjoint(record)
    assert record["opened"] == "2026-12-01"


@pytest.mark.parametrize(
    ("title", "kind", "level"),
    [
        ("Senior Data Engineer", "data engineer", "senior"),
        ("Analytics Engineer", "analytics engineer", None),
        ("Staff Software Engineer - Data Platform", "data engineer", "principal"),
        ("Machine Learning Engineer", "ml and ai", None),
        ("Data Analist", "data analyst", None),
        ("Werkstudent Data Science", "data scientist", "intern"),
        ("Ingeniero de datos", "data engineer", None),
        ("Leadership Programme", None, None),
    ],
)
def test_kind_and_level_come_from_the_words_of_the_title(title, kind, level):
    record = role_record({**ROW, "title": title}, [])
    assert (record.get("kind"), record.get("level")) == (kind, level)


def test_the_read_level_wins_over_the_title():
    assert role_record({**ROW, "seniority": "lead"}, [])["level"] == "lead"


def test_only_a_web_address_becomes_a_link():
    assert role_record({**ROW, "url": "javascript:alert(1)"}, [])["url"] == ROW["source_url"]
    bad = {**ROW, "url": "javascript:alert(1)", "source_url": "data:text/html,x"}
    assert "url" not in role_record(bad, [])


@pytest.fixture
def wh(tmp_path):
    db = Warehouse(str(tmp_path / "site.duckdb"))
    db.init_schema()
    db.execute("""
        create table marts.FT_JOB_POSTING as
        select md5(i::varchar) as canonical_job_id, 'job ' || i as source_job_id,
            'Data Engineer' as title, 'Acme' as company_name, if(i = 3, 'US', 'NL') as country_code,
            'Utrecht' as location_raw, if(i = 0, 'adzuna', 'ats') as source,
            'https://acme.example/' || i as apply_url, 'https://acme.example' as source_url,
            now() as posted_at, now() as last_seen_at, null::varchar as salary_raw,
            'en' as detected_language, true as is_enriched, if(i = 4, 'enrich/v2', 'enrich/v3') as enrichment_prompt_version, null::varchar as seniority,
            null::varchar as employment_type, null::varchar as remote_policy,
            null::boolean as is_remote_raw, ['en'] as working_languages,
            i <> 1 as is_active, i <> 2 as is_target_role
        from range(7) t(i)""")
    db.execute(
        "create table marts.FT_JOB_LIFECYCLE (source varchar, source_job_id varchar, opened_on date)"
    )
    db.execute(
        "create table marts.DT_SKILL as select 'dbt' as skill_key, 'dbt' as skill, 'warehouse' as category, true as is_tool"
    )
    db.execute(
        "create table staging.skill_aliases as select 'dbt' as alias, 'dbt' as skill_key, 'any case' as match"
    )
    db.execute("create table staging.employer_boards as select 'ashby' as ats")
    db.execute("""
        create table marts.FT_JOB_SKILL as
        select canonical_job_id, 'dbt' as skill_key, 'required' as need, 'We use dbt.' as quote
        from marts.FT_JOB_POSTING""")
    yield db
    db.close()


def test_only_open_data_roles_of_public_sources_are_written(wh, tmp_path):
    files = build(wh, minimum=1)
    assert "adzuna" not in PUBLIC_SOURCES
    assert (
        len(files["roles"]) == 3
    )  # of 7: a private source, a closed one, not a data role, not in Europe
    assert all(r["skills"] == [[0, 1]] for r in files["roles"])
    # One of them was read with a prompt that got languages wrong.
    assert files["meta"]["read"] == 2
    assert sum("languages" in r for r in files["roles"]) == 2
    published = {r["id"] for r in files["roles"]}
    quoted = {i for name, body in files.items() if name.startswith("quotes/") for i in body}
    assert quoted == published
    write(files, tmp_path)
    assert json.loads((tmp_path / "meta.json").read_text())["roles"] == 3


def test_a_day_with_too_few_roles_is_not_published(wh):
    with pytest.raises(SystemExit, match="refusing"):
        build(wh)
