# ADR 0017 — Closed means the board was read without it

**Status:** Accepted
**Date:** 2026-12-30

## Context

"Open" was a guess for every role: seen in the last seven days. A role filled on
Monday stayed in the list until the next one, and "how long do roles stay open"
had no honest answer.

Employers' own boards are read in full every day (ADR 0013), so for them a role
that is missing was taken down. Except when the board did not answer, when one
advert's page failed, or when a job listed once per site was stored under its
other copy. In the postings table all of these look the same as a closed role.

## Decision

**1. Store each successful read of a board,** in `raw.raw_board_read`: which
board, when, and the id of every data role it listed in our markets, including
those not stored that day. A board that fails leaves no row.

**2. A role is closed when its board was read and did not list it.** The rule is
in one place, `int_job_lifecycle` (published as `FT_JOB_LIFECYCLE`), one row per posting on an employer's board.
`FT_JOB_POSTING.is_active` follows it, so a closed role leaves the lists the same
day. A role that comes back is open again. When
a job has several copies, one that its board took down does not close the others.

**3. A date only when it is known.** `closed_on` is empty when more than three
days passed between the last read with the role and the first one without it.
`opened_on` is the board's own date, or empty. `days_open` needs both.

**4. Other sources keep the seven-day rule and are not in the table.** They send
a page of results, and leaving it is not closing.

**5. The daily flow creates missing raw tables itself,** because dbt now reads one
that production does not have until the first run after the merge.

## Consequences

Closing dates start on 30 December 2026. Nothing can be said about earlier ones.

Any "typical days open" is biased at first: roles that close within the first
weeks are the short ones, and those still open are not counted. It should not be
published until the open ones are accounted for (a survival estimate).

A board that stops answering for good never closes anything, so the seven-day
rule still applies to its roles as a limit.

A copy on another job site can outlive the employer's own by a few days. The role
stays open until that site drops it too.

A role whose title or place changes until it is no longer a data role in our
markets counts as closed.

## Alternatives considered

**Infer that a board was read from its other roles.** Rejected: a board whose
only data role closes would never be seen to answer, and that is the common case.

**Store every job every board lists.** Rejected: tens of thousands of ids a day,
to cover the rare role that changes its title.

**Treat a role as closed after two missed days, whatever the reason.** Rejected:
it is the guess this replaces, with a shorter window.
