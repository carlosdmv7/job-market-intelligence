# ADR 0013 — Employers' own job boards are the main source

**Status:** Accepted
**Date:** 2026-12-29

## Context

What the app can say is limited by how much text a source sends. Measured on
29 Dec 2026, median characters per advert: Adzuna 500, JobTech 3,894, Arbeitnow
6,475, employers' boards 7,897. Adzuna is the only source for Spain and the main
one for the Netherlands and Germany, and a stack is found in 42% of its open
roles, against about 84% of the rest.

Reading up to a fixed number of postings a day has a second cost. A role that is
pushed out of the page of results looks the same as one that was filled, so
"open" and "closed" are guesses for those sources.

The `ats` source already read 33 employers' own boards, for Ireland only,
because the other markets had Adzuna.

## Decision

**1. Read 252 employers' boards on nine applicant-tracking systems,** for the
Netherlands, Spain, Sweden, Ireland and Germany, plus roles open to all of Europe.

**2. The list is data.** `employer_boards.csv` is a dbt seed that the scraper
reads too, so what is covered can be queried, reviewed and corrected without
touching code.

**3. Always in full, never capped.** The source sets its own limit. A role that
is no longer on a board that was read has been taken down.

**4. One board failing is logged; most of them failing fails the source.** The
first is an employer changing system. The second is us, and it must not look like
a day with few openings.

## Consequences

The first full run read 252 boards in about 30 seconds and kept 431 open data
roles, almost all with the whole advert.

It is a **sample of employers, not a market**. The list leans towards technology
companies and towards those that use one of these nine systems. A country's
count here says who is on the list, so countries are compared by shares, never
by totals, and the app keeps saying so.

The first run also adds about 400 adverts to the LLM's queue, two to three days
of the free quota. Until then they say "not yet classified", as any other.

Some boards keep adverts open for years. The date is shown as the board gives it.

## Alternatives considered

**Fetch the full text behind each Adzuna link.** Rejected: one page request per
advert, against sites that block it, to repair a source that is still capped.

**LinkedIn and Indeed.** Rejected: their terms forbid automated reading.

**Discover boards automatically every day.** Rejected for now: thousands of
guesses at other people's servers to find a handful of employers. The list is
extended by hand.
