"""The SQL macro and the Python matcher must agree.

``jmi_is_target_role`` (dbt) and ``is_target_role`` (jmi_scrapers) express the
same scope decision on two sides of the stack: the scrapers apply it at ingest,
the mart applies it to rows that landed before the filter existed. Two copies
of a regex drift, and the drift would be invisible — the app would quietly show
a different corpus than the scrapers collect.

So this pins them together. Offline: the SQL side runs on an in-memory DuckDB,
no warehouse needed. Verified against all 12,773 real titles when written; the
fixtures below are the cases that actually distinguish the two.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pytest

from jmi_core.roles import is_target_role

_MACRO = Path(__file__).resolve().parents[2] / "dbt" / "jmi" / "macros" / "jmi_is_target_role.sql"

TITLES = [
    # kept
    "Data Engineer",
    "Senior Data Engineer (m/w/d)",
    "Analytics Engineer",
    "Senior Data Analyst, People Analytics",
    "Machine Learning Engineer",
    "Multimodal ML Engineer",
    "MLOps Specialist",
    "AI Engineer (m/w/d)",
    "Senior AI/ML Consultant",
    "Senior BI Developer",
    "Working Student - Market & Business Intelligence (f/m/x)",
    "Data Platform Engineer",
    "Big Data Architect",
    "LLM Research Engineer",
    "ETL Developer",
    # dropped
    "Hotel Executive Assistant Manager",
    "Steuerberater (m/w/d) in Wiehl",
    "Senior Sales Executive (m/w/d)",
    "Transactional Financial Controller",
    "Abteilungsleiter / Department Manager (m/w/d)",
    "Senior Corporate Infrastructure Engineer",
    "Graduate New Business Executive at SetSales",
    # the regression: an early pattern anchored only the front of each term and
    # matched "BI" inside "Bildung", re-admitting the noise it removes.
    "Werkstudent (m/w/d) Redaktion Bildung.Table",
    "Bildungsreferent (m/w/d)",
    "Senior Mobile Engineer - Retail",
    # "BI" is a word on its own in "Bi-lingual": Dublin's multilingual sales roles
    # came in through it until both sides removed the word before matching.
    "Sr. Key Account Executive (Bi-lingual) German, or Italian or Spanish Speakers",
    "Bi lingual Customer Success Manager",
    "Bi-lingual Data Analyst (German)",  # kept: still a data role
    # A building, a law and piecework, none of them a data role.
    "Data Centre Technician - Alava, Spain",
    "Senior Design Engineer, AEC (Data Centers)",
    "Data-Center Shift Engineer",
    "Head of Data Protection",
    "Data Privacy Compliance Specialist",
    "Data Annotation Contributor - EEA Based",
    "Data Engineer, Data Centers",  # kept
]


def _sql_expression() -> str:
    """The macro's whole expression, from the real file, with the column as a
    parameter. The whole of it, not only the pattern: the bi-lingual removal
    runs before the match, and a test of the pattern alone would not see it."""
    text = _MACRO.read_text(encoding="utf-8")
    match = re.search(r"\{% macro jmi_is_target_role\(col\) %\}(.*?)\{% endmacro %\}", text, re.S)
    assert match, "could not find the jmi_is_target_role macro body"
    body = match.group(1)
    assert body.count("{{ col }}") == 1, "the column should be referenced exactly once"
    return body.replace("{{ col }}", "?")


@pytest.mark.parametrize("title", TITLES)
def test_sql_macro_and_python_matcher_agree(title):
    conn = duckdb.connect()
    sql_says = conn.execute(f"select {_sql_expression()}", [title]).fetchone()[0]
    assert bool(sql_says) is is_target_role(title), title


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Data Centre Technician", False),
        ("Technical Program Manager, Data Centers", False),
        ("Data Protection and Compliance Consultant (m/f/d)", False),
        ("Data Engineer, Data Centers", True),
        ("Data Centric Engineer", True),
    ],
)
def test_a_phrase_that_only_holds_the_word_data_is_not_a_data_role(title, expected):
    assert is_target_role(title) is expected
