"""The Python lookup and the dbt model must name the same country."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pytest

from jmi_scrapers.places import SEED, country_of

_MODEL = Path(__file__).resolve().parents[2] / "dbt/jmi/models/staging/stg_locations.sql"

LOCATIONS = {
    "London - The River Building HQ": "GB",
    "Dublin": "IE",
    "Dublin, OH": "US",
    "Belfast, Northern Ireland": "GB",
    "Zürich Oerlikon, Zürich, Schweiz": "CH",
    "Raunheim, Hessen": "DE",  # "Essen" is inside "Hessen"
    "De Meern, Utrecht, Nederland": "NL",
    "Paris, Île-de-France, France": "FR",
    "Berlin; Munich; Remote": "DE",
    "Hamburg or Amsterdam": "DE",
    "Boadilla del Monte, Madrid": "ES",
    "Remote - EMEA": None,
    "Homeoffice": None,
    "Toronto, CA": "CA",
    "Dublin, GA": "US",
    "Unterschleißheim": "DE",
    "Łódź": "PL",
    "København": "DK",
}


@pytest.fixture(scope="module")
def sql_country():
    """The real model, with its two inputs pointed at the seed file and a list."""
    conn = duckdb.connect()
    conn.execute("create table raw_jobs (location_raw varchar)")
    conn.executemany("insert into raw_jobs values (?)", [[x] for x in LOCATIONS])
    sql = _MODEL.read_text(encoding="utf-8")
    sql = re.sub(r"\{\{ config\(.*?\) \}\}", "", sql)
    sql = re.sub(r"\{\{ source\(.*?\) \}\}", "raw_jobs", sql)
    sql = re.sub(r"\{\{ ref\('places'\) \}\}", f"read_csv('{SEED}', header=true)", sql)
    assert "{{" not in sql
    return {loc: country for loc, country, _ in conn.execute(sql).fetchall()}


@pytest.mark.parametrize("location", LOCATIONS)
def test_python_and_dbt_agree(sql_country, location):
    assert country_of(location) == sql_country.get(location) == LOCATIONS[location]


def test_no_location_is_no_country():
    assert country_of(None) is None
    assert country_of("") is None
