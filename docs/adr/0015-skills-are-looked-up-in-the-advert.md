# ADR 0015 — Skills are looked up in the advert, not asked of the LLM

**Status:** Accepted
**Date:** 2026-12-29
**Amends:** [ADR 0007](0007-fit-first-and-batched-enrichment.md), which took a
posting's stack from the LLM.

## Context

Fit is the product, and it is only as good as the list of skills behind it. That
list was `technologies`, free text written by the LLM. On a local copy of the
warehouse, on 29 December 2026:

- It held 2,964 different names. "powerbi", "power bi" and "Power BI" were
  separate skills, and so were "postgres" and "postgresql".
- Without Adzuna, whose teasers rarely name a tool, the LLM had read 538 of the
  947 open roles. The free quota is the limit, so the rest had no stack.
- Of the 2,956 times it named a skill the project knows, 203 (7%) were not in the
  advert, most often Python and SQL. Nothing caught this.

## Decision

**1. A fixed list of skills.** The `skills` seed has one row per skill, and
`skill_aliases` the names it goes by. Adding a skill is a line in a file.

**2. dbt looks for those names in the advert.** `FT_JOB_SKILL` has one row per
role and skill, with a quote. A skill whose name is not in the text cannot be in
the table, whoever says so. It costs no quota and covers every advert on the day
it arrives.

**3. The LLM decides only what a list cannot.** "Go" and "R" are also words and
letters, so they count only where the LLM named them too. Names the LLM gives
that the list lacks go to `stg_skill_candidates`, commonest first, for review.

## Consequences

On the same 947 roles, 828 now have at least one tool, against 445 with a stack
from the LLM. Adzuna's teasers go the other way, 159 against 297 of 748: the text
is too short to name much, and what the LLM added there cannot be checked. Those
roles are leaving the public marts.

A name in the text is not always a requirement. "We help clients move to Azure"
counts as Azure, and the table does not yet say whether a skill is required or a
plus. That needs reading, so it stays with the LLM
([ADR 0016](0016-ask-the-llm-once-and-derive-the-rest.md)).

`technologies` stays until nothing reads it.

## Rejected alternatives

- **Clean the LLM's names with the alias list and stop there.** It fixes the
  spelling, not the coverage or the invented skills.
- **Ask the LLM for a quote per skill.** Checking it needs the same text search,
  and it makes every answer longer. Taking the quote from the text is cheaper and
  cannot be wrong about what the advert says.
- **Embeddings.** They would match skills phrased in other words, at the price of
  a match nobody can explain in one sentence.
