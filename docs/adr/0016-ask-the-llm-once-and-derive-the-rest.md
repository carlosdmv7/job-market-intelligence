# ADR 0016 — Ask the LLM once, and derive the rest

**Status:** Accepted
**Date:** 2026-12-29
**Amends:** [ADR 0007](0007-fit-first-and-batched-enrichment.md) (batched
requests), [ADR 0010](0010-cross-check-instead-of-hand-labels.md)

## Context

Prompt v2 put ten adverts in one request and cut each to 3,000 characters. The
cross-check of ADR 0010 then showed the language answers getting worse: for Dutch
data roles, "English is enough" went from 0.4% to 27%. In 257 answers the model
said that a local language was required and that English was enough.

Two causes. The prompt asked two questions with one answer, and nothing stopped
them from disagreeing. And adverts state their languages near the end, after the
cut.

[ADR 0015](0015-skills-are-looked-up-in-the-advert.md) also left a question that
only reading can answer: is a skill required, or a plus?

## Decision

**1. One question about languages.** The model lists the languages the job
requires. Whether a local language is needed and whether English is enough are
worked out from that list in code, so they cannot contradict each other.

**1a. English is required only if the advert names it.** In an advert in another
language, an English that the text never mentions is dropped in code. The stored
reply keeps what the model said.

**2. Skills in two lists, required and nice to have.** `FT_JOB_SKILL.need` says
which. A skill the advert names and the model lists in neither is `mentioned`. An
advert that was not read with this prompt has no value: not yet classified.
`mentioned` is not "not needed". On the first adverts it held the employers where
a founder used to work, and also S3, which the role does ask for and the model
left out. It is shown as named in the advert, and never counted against a role.

**3. Adverts are cut at 8,000 characters, still ten to a request.** The quota
counts requests, not text.

**4. The prompt version is a constant next to the prompt,** not a setting, and an
open role read with an older version is read again, after the unread ones.

**5. The stored reply is the record.** The two lists stay in `raw_response` and
are typed in staging, so production needs no migration.

## Evidence, and its limit

Thirty real adverts, read by both versions on 29 December 2026: contradictions
went from 2 to 0. "English is enough" went from 3 to 0 of 7 Dutch adverts, and
from 4 to 1 of 8 German ones, and that one does ask for English and call German a
plus. In Swedish it stayed at 3 of 7. Those three never say that English alone is
enough, so the rule about the advert's own language was made stricter.

Measured on 30 December on 38 adverts (Swedish, Dutch, German, Spanish): 36
answers include the advert's own language. The other two are adverts that ask for
fluent English and name no other language. The same check found the opposite
error: 11 answers required English where the advert never mentions it. Whether a
text names English can be looked up, so the classifier now drops it (point 1a).

These adverts show that the contradiction is gone. They are not an accuracy
figure, and none is claimed.

## Consequences

Every open role has to be read again, at about 200 a day, so answers from v2 and
v3 live side by side for some days. `prompt_version` tells them apart.

## Rejected alternatives

- **Five adverts per request.** It halves the coverage, and ten full adverts came
  back complete and in order.
- **Fix the contradiction afterwards in dbt.** There is no way to know which of
  the two answers was the wrong one.
