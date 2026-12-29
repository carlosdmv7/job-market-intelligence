"""What is worked out from the LLM's answer instead of asked for."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from jmi_enrichment.models import LLMJobClassification
from jmi_enrichment.prompts import MAX_BATCH_DESCRIPTION_CHARS, build_batch_user_prompt

VISA = {"status": "unclear", "confidence": 0.5}


@pytest.mark.parametrize(
    ("languages", "local", "english_enough"),
    [
        (["en"], False, True),
        (["NL", "en"], True, False),
        (["sv"], True, False),
        ([], None, None),  # an empty answer is no answer
        (None, None, None),
    ],
)
def test_the_language_fields_cannot_contradict_each_other(languages, local, english_enough):
    c = LLMJobClassification(visa=VISA, required_languages=languages)
    assert (c.requires_local_language, c.english_sufficient) == (local, english_enough)


def test_a_skill_in_both_lists_is_required():
    c = LLMJobClassification(
        visa=VISA, required_skills=["SQL", "dbt"], nice_to_have_skills=["DBT", "Airflow"]
    )
    assert c.nice_to_have_skills == ["Airflow"]
    assert c.technologies == ["sql", "dbt", "airflow"]


def test_an_answer_to_an_older_prompt_is_left_as_it_was():
    c = LLMJobClassification(
        visa=VISA, technologies=["dbt"], requires_local_language=True, english_sufficient=True
    )
    assert c.technologies == ["dbt"]
    assert c.english_sufficient is True


def test_the_prompt_does_not_give_away_the_detected_language():
    """ADR 0010 checks one against the other, so the model must not be told."""
    prompt = build_batch_user_prompt([{"title": "Data Engineer", "detected_language": "xx"}])
    assert "xx" not in prompt


def test_dbt_knows_how_much_of_an_advert_is_read():
    project = Path(__file__).resolve().parents[2] / "dbt/jmi/dbt_project.yml"
    found = re.search(r"advert_chars_read: (\d+)", project.read_text(encoding="utf-8"))
    assert found and int(found.group(1)) == MAX_BATCH_DESCRIPTION_CHARS
