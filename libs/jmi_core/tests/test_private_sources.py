"""Private sources (ADR 0014) must not reach anything this public repo ships."""

from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pytest

from jmi_core.schema import PRIVATE_SOURCES

_REPO = Path(__file__).resolve().parents[3]
_PRIVATE = sorted(PRIVATE_SOURCES)


def test_dbt_and_python_agree_on_which_sources_are_private():
    project = (_REPO / "dbt/jmi/dbt_project.yml").read_text(encoding="utf-8")
    listed = re.search(r"^  private_sources: (\[.*\])$", project, re.M)
    assert listed, "private_sources is missing from dbt_project.yml"
    assert sorted(json.loads(listed[1])) == _PRIVATE


@pytest.mark.parametrize("table", ["FT_JOB_POSTING", "FT_JOB_SNAPSHOT_DAILY", "DT_SOURCE"])
def test_the_demo_sample_has_no_private_rows(table):
    path = _REPO / "app/demo" / f"{table}.parquet"
    sql = f"select count(*) from '{path}' where list_contains(?, source)"
    assert duckdb.execute(sql, [_PRIVATE]).fetchone() == (0,)


def test_the_eval_set_has_no_private_adverts():
    lines = (_REPO / "evals/golden_set.jsonl").read_text(encoding="utf-8").splitlines()
    assert {json.loads(line)["source"] for line in lines}.isdisjoint(_PRIVATE)
