"""Which country a location text names.

Reads the ``places`` dbt seed, the same list ``stg_locations`` joins to, and
applies the same order: a country beats a region, a region beats a city, and
between two of a kind the one written first wins. The two sides do different
jobs: here it decides which roles of a worldwide board to keep, and in dbt it
fills the country a source did not send. ``test_places.py`` runs both.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from functools import cache
from pathlib import Path

SEED = Path(__file__).resolve().parents[2] / "dbt" / "jmi" / "seeds" / "places.csv"
_KINDS = ("country", "region", "city")
#: Letters of their own, not accented ones, so NFD leaves them whole.
_LETTERS = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ß": "ss"})


@cache
def _places() -> dict[str, tuple[int, str]]:
    with SEED.open(encoding="utf-8", newline="") as f:
        return {r["place"]: (_KINDS.index(r["kind"]), r["country_code"]) for r in csv.DictReader(f)}


def _words(text: str) -> str:
    plain = text.lower().translate(_LETTERS)
    ascii_text = "".join(
        c for c in unicodedata.normalize("NFD", plain) if not unicodedata.combining(c)
    )
    return f" {re.sub(r'[^a-z0-9]+', ' ', ascii_text).strip()} "


@cache
def country_of(location: str | None) -> str | None:
    """'Dublin, OH' -> 'US', 'Zürich Oerlikon' -> 'CH', 'Remote' -> None."""
    if not location:
        return None
    text = _words(location)
    hits = [
        (kind, text.index(f" {place} "), -len(place), country)
        for place, (kind, country) in _places().items()
        if f" {place} " in text
    ]
    return min(hits)[3] if hits else None
