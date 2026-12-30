# ADR 0014 — Some sources are read but not published

**Status:** Accepted
**Date:** 2026-12-29

## Context

Adzuna's API terms, read on 29 December 2026, allow personal job search and
publishing its listings with a linked "Adzuna" label on each one. They ask for a
commercial licence to "publish figures derived from our listings (such as vacancy
counts or average salaries)".

The app did the opposite: counts and charts built on those listings, and no label.
Another clause allows personal and academic research with attribution, and a
portfolio might fit it. That is an argument, not a permission.

The data was also the weakest we had: 500 characters per advert, capped at 200
postings a day. Employers' own boards now cover the same countries with the whole
advert (ADR 0013).

## Decision

**1. A source is public or private,** in one list: the dbt var `private_sources`,
mirrored by `PRIVATE_SOURCES` in `jmi_core`. Adzuna is the only private one.

**2. Everything in `marts` can be published.** Private sources are filtered out
before deduplication, so no public role takes its text, dates or status from one.
The app, its demo sample, the text-to-SQL agent and the public evaluation set read
nothing else.

**3. Private roles go to `leads.FT_JOB_LEAD`,** for personal job search. The agent
cannot name that schema: its allow-list holds the marts only (ADR 0012).

**4. Private roles are not read by the LLM.** Nobody would see the result.

## Consequences

The rule is checked in three places: a dbt test on the published models, a test on
the files committed to this repo, and one that the two lists agree.

The history changes. Trends are recomputed without Adzuna for every day, so they
stay comparable with each other, but not with a screenshot taken before.

Fewer roles are shown, and most of them now come with their full text.

Rows committed earlier remain in the git history of this repository.

## Alternatives considered

**Label the listings and leave them out of every figure.** Allowed by the terms, but
every query would have to remember the exception, and one that forgot would be a
breach nobody notices.

**Ask Adzuna for permission.** Still possible. If they agree, the change is one word
in one list.

**Stop collecting it.** Rejected: personal job search is what the terms allow, and
it still finds employers whose board we do not know.
