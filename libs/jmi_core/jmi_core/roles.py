"""Which job titles this project is about.

The definition lives in core because three layers need the same answer and a
disagreement between them is silent: the scrapers use it to decide what to
ingest, the enrichment selector uses it to decide where scarce LLM quota goes,
and dbt mirrors it as ``jmi_is_target_role`` to flag rows already in the
warehouse. ``scrapers/tests/test_target_role_parity.py`` pins the Python and
SQL spellings against each other over real corpus titles.
"""

from __future__ import annotations

import re

#: The same scope decision as DATA_ROLE_QUERIES, for the boards that have no
#: server-side search. Adzuna and JobTech are asked for data roles; Remotive,
#: Arbeitnow and RemoteOK hand back their whole board, so the filter has to
#: happen here instead.
#:
#: Without it those three were 10,384 of the corpus's 12,584 postings, and
#: roughly nine in ten were Steuerberater, hotel managers and sales executives
#: — noise that drowned the data roles in every list the app renders.
#:
#: Matched against the *title* only. A description mentioning "data" in passing
#: says nothing about the role; a title is the board's own summary of it.
_TARGET_ROLE_TERMS: tuple[str, ...] = (
    r"data",  # data engineer/analyst/scientist/platform/governance/ops
    r"analytics?",
    r"machine\s+learning",
    r"ml\s*ops",
    r"ml\s+engineer",
    r"\bml\b",
    r"ai\s+engineer",
    r"\bai\b\s*/\s*ml",
    r"business\s+intelligence",
    r"\bbi\b",
    r"\betl\b",
    r"\bdbt\b",
    r"data\s*warehouse",
    r"datawarehouse",
    r"big\s*data",
    r"\bllm\b",
)

#: Every term is word-anchored on both sides. An early version anchored only the
#: front and matched "BI" inside "Bildung" — which is the kind of bug that
#: quietly re-admits the noise the filter exists to remove.
TARGET_ROLE_PATTERN = re.compile(
    "(?:" + "|".join(t if t.startswith(r"\b") else rf"\b{t}\b" for t in _TARGET_ROLE_TERMS) + ")",
    re.IGNORECASE,
)


#: Phrases that hold one of the words above and mean something else: a data centre
#: is a building, data protection is law, annotation is piecework, and "bi-lingual"
#: is a staple of Dublin's sales roles. They are removed before matching rather
#: than excluded by the pattern: a lookahead would do it here, but DuckDB's RE2
#: has none, and the SQL mirror must match. Removing the words, rather than
#: dropping every title that has them, keeps "Data Engineer, Data Centers".
MISLEADING_PATTERN = re.compile(
    r"\b(?:bi[\s-]+lingual"
    r"|data[\s-]*cent(?:er|re)s?"
    r"|data[\s-]+(?:protection|privacy|annotation|label+ing|entry))\b",
    re.IGNORECASE,
)


def is_target_role(title: str | None) -> bool:
    """Is this title a data/analytics/ML role worth ingesting?"""
    return bool(title and TARGET_ROLE_PATTERN.search(MISLEADING_PATTERN.sub(" ", title)))
