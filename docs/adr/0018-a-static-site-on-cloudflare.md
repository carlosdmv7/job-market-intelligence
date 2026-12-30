# ADR 0018 — A static site on Cloudflare, instead of Streamlit

**Status:** Accepted. Streamlit stays live until the site has replaced it.
**Date:** 2026-12-30

## Context

The app is the first thing most people see of this project. On Streamlit it
sleeps, takes about nine seconds to wake, does not fit a phone, cannot share a
search as a link, and needs a database token on the host.

The data is small and slow: about 900 open public roles, 80 KB compressed,
rebuilt once a day.

## Decision

**1. A static site** (Next.js export, TypeScript) in `web/`. The browser
downloads the open roles once and does the ranking itself. There is no server,
API or database behind it.

**2. The data is a build input.** `jmi_flows.export_site` writes JSON from the
marts in CI, after each pipeline run that changed them. The warehouse token never
leaves that step.

**3. One file decides what is public:** an explicit list of columns, of sources
and of countries. The advert's text is not in it, only facts, one short quote per
skill and the link to the original. A day with fewer than 300 roles is refused,
and the site keeps the last good one.

**4. The address is the state.** Every search is a link. The browser remembers
the last one; there are no accounts.

**5. A pasted CV stays on the device.** The matching runs in the page, and the
Content-Security-Policy lets it talk to its own site only.

**6. A fit is a rule anyone can check.** At least three quarters of what the role
asks for, when it names three tools or more. "Learn this next" counts the roles
one more skill would tip over that line. No score is shown, because a percentage
would claim more than counting words can support.

**7. Cloudflare's free plan serves the files,** published by Wrangler. A role that
the LLM has not read says so on the page.

## Consequences

The logic of matching now lives in TypeScript (`web/lib/match.ts`), and the skill
lookup exists twice: in dbt for adverts, in `web/lib/cv.ts` for a pasted CV. Both
read the same list of names, which is exported with the data.

Anybody can download the JSON. That is the reason for point 3.

Market trends, the sponsor register and Ask the Data are not on the site yet.

## Alternatives considered

**Keep Streamlit.** Rejected: its start-up time, layout and hosting are the limits.

**An API over MotherDuck.** Rejected: a token to guard and a quota to watch, to
serve a file that changes once a day.

**GitHub Pages.** It would work today. Cloudflare can also run the small Worker
that Ask the Data needs, and set response headers, which Pages cannot.

**Terraform from the first day.** Postponed until that Worker exists. One folder of
files has no infrastructure to describe, and Terraform would need somewhere to
keep its state.
