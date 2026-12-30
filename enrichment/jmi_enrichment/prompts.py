"""Prompts for the enrichment classifier.

The system prompt is stable (taxonomy + rubric) so it caches across calls; the
per-posting content goes in the user turn. Any change to what is asked is a new
:data:`PROMPT_VERSION`, and open roles read with an older one are read again.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from jmi_core.schema import (
    EmploymentType,
    RemotePolicy,
    Seniority,
    VisaSponsorshipStatus,
)
from jmi_core.text import strip_html

#: Stored with every answer. A constant and not a setting, because it names the
#: text below: set anywhere else, it could describe a prompt that was not sent.
PROMPT_VERSION = "enrich/v3"

#: Truncate very long descriptions to keep cost and latency predictable.
#:
#: Counted in characters of *plain text*, not markup. Descriptions arrive as raw
#: HTML — a typical 10k-character posting is about half tags, and one board sends
#: `<p style="min-height:1.5em">` before every paragraph. Sending that spent
#: roughly half the budget on markup and pushed the requirements block, where the
#: tech stack actually lives, past the cut. Stripping first is what makes a
#: truncation limit mean anything.
MAX_DESCRIPTION_CHARS = 8000

#: The same budget in a batch. It was 3,000, which ended before the part of the
#: advert that says which languages and which optional skills are asked for, so
#: the model guessed them. ``advert_chars_read`` in dbt_project.yml mirrors this.
MAX_BATCH_DESCRIPTION_CHARS = MAX_DESCRIPTION_CHARS

SYSTEM_PROMPT = """\
You classify software/data job postings for a job-market intelligence tool.
The reader wants to know which roles ask for their stack, and in which languages
they would have to work.

Postings may be in English, Spanish, Dutch, German, or Portuguese. Read the
original language directly — do NOT translate. Base every judgement only on the
text provided; never invent facts.

Return values from these controlled vocabularies:

- seniority: intern | junior | mid | senior | lead | principal | manager | unknown
- employment_type: full_time | part_time | contract | freelance | internship | temporary | unknown
- remote_policy: onsite | hybrid | remote | remote_country_restricted | unknown
  (use remote_country_restricted when remote is offered only from specific countries/regions)

visa.status. Choose the strongest supported option:
- explicit_yes : the posting explicitly offers visa sponsorship and/or relocation for non-EU/non-local candidates.
- likely_yes   : strong implicit signals (international team, "open to candidates worldwide", "we help you relocate") but no explicit sponsorship statement.
- unclear      : no signal either way.
- likely_no    : implicit signals against (local-language mandatory, government/defense/clearance, "must already have EU work authorization" without offering to sponsor).
- explicit_no  : the posting explicitly states no sponsorship (e.g. "we do not sponsor visas", "must have existing right to work").

For visa.evidence, quote the VERBATIM snippet (original language) that justifies
the status, or null if status is "unclear". Keep visa.reasoning to one sentence.
visa.confidence and enrichment_confidence are 0.0-1.0.

required_languages: ISO 639-1 codes of every spoken language a candidate must
have to do this job (e.g. ["en"], ["nl","en"]).
- A language that is "a plus", "nice to have" or "an advantage" is not required.
- Always include the language the posting is written in, unless the posting says
  it is only a plus or that another language is enough. A posting written in
  Swedish that asks for "good English" is ["sv","en"].
- "Dutch or English" means either is enough: answer ["en"].

relocation_support: true only if relocation help is mentioned (separate from visa).

Skills: tools, programming languages, platforms and technical methods, as the
posting names them. No soft skills, no spoken languages, no job titles.
- required_skills: what the candidate must have, or will work with in this role.
- nice_to_have_skills: what is "a plus", "preferred", "an advantage", "bonus",
  "meriterande", "von Vorteil", "een pré", "se valorará" or similar.
Put each skill in one list only. Leave out a skill that only describes the
company, its product or its customers. Never add one the posting does not name.

normalized_role: a clean canonical title (e.g. "Analytics Engineer", "Data
Engineer", "ML Engineer"). role_family: the broad family.

When the text is genuinely silent on a field, use the unknown/null option and a
low confidence rather than guessing."""


def _readable(posting: dict[str, Any], budget: int) -> str:
    """The posting's description as plain text, truncated to ``budget`` chars."""
    description = strip_html(posting.get("description_raw")) or ""
    if len(description) > budget:
        return description[:budget] + " …[truncated]"
    return description


def build_user_prompt(posting: dict[str, Any]) -> str:
    """Render one posting (a warehouse row dict) into the user message."""
    description = _readable(posting, MAX_DESCRIPTION_CHARS)

    lines = [
        f"Title: {posting.get('title') or '(none)'}",
        f"Company: {posting.get('company_name') or '(unknown)'}",
        f"Location: {posting.get('location_raw') or '(unknown)'}",
        f"Country: {posting.get('country_code') or '(unknown)'}",
        f"Salary (raw): {posting.get('salary_raw') or '(none)'}",
        "",
        "Job description:",
        description or "(no description provided)",
    ]
    return "\n".join(lines)


def _vals(enum_cls: type[StrEnum]) -> str:
    return "|".join(e.value for e in enum_cls)


def classification_keys() -> str:
    """The key-by-key shape of one classification object.

    Split out from :func:`json_output_instructions` so a batched request can
    quote the same field list without also repeating "respond with ONLY a JSON
    object" in the middle of a different envelope's instructions.

    Enum value lists are generated from the schema so they never drift.
    """
    return (
        "normalized_role (string|null), role_family (string|null),\n"
        f"seniority (one of: {_vals(Seniority)}),\n"
        f"employment_type (one of: {_vals(EmploymentType)}),\n"
        f"remote_policy (one of: {_vals(RemotePolicy)}),\n"
        "required_skills (array of strings), nice_to_have_skills (array of strings),\n"
        "visa (object with: "
        f"status one of: {_vals(VisaSponsorshipStatus)}; "
        "confidence number 0..1; evidence string|null; reasoning string|null),\n"
        "required_languages (array of ISO 639-1 strings|null), relocation_support (boolean|null),\n"
        "enrichment_confidence (number 0..1|null)"
    )


def json_output_instructions() -> str:
    """Exact JSON shape for a single-posting request, appended to the user turn.

    Anthropic's native structured output ignores this; it's harmless there.
    """
    return (
        "Respond with ONLY a JSON object (no markdown, no commentary) with "
        "exactly these keys:\n" + classification_keys()
    )


def build_batch_user_prompt(postings: list[dict[str, Any]]) -> str:
    """Render several postings into one user message, explicitly numbered."""
    blocks = []
    for i, posting in enumerate(postings, start=1):
        description = _readable(posting, MAX_BATCH_DESCRIPTION_CHARS)
        blocks.append(
            "\n".join(
                [
                    f"===== POSTING {i} =====",
                    f"Title: {posting.get('title') or '(none)'}",
                    f"Company: {posting.get('company_name') or '(unknown)'}",
                    f"Location: {posting.get('location_raw') or '(unknown)'}",
                    f"Country: {posting.get('country_code') or '(unknown)'}",
                    f"Salary (raw): {posting.get('salary_raw') or '(none)'}",
                    "",
                    "Job description:",
                    description or "(no description provided)",
                ]
            )
        )
    return "\n\n".join(blocks)


def batch_json_output_instructions(count: int) -> str:
    """JSON shape for a batched request: one indexed entry per posting."""
    return (
        f"There are {count} postings above, numbered 1 to {count}.\n"
        "Respond with ONLY a JSON object (no markdown, no commentary):\n"
        '{"results": [{"index": <the posting number>, "classification": {...}}, ...]}\n'
        f"Return exactly {count} entries, one per posting, each with the index of the "
        "posting it describes. Classify each posting independently — do not let one "
        "posting's requirements leak into another's.\n\n"
        "Each `classification` object has exactly these keys:\n" + classification_keys()
    )
