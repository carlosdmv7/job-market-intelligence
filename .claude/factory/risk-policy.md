# Factory risk policy

The tier decides how many reviewers a change gets and whether the factory may
call it ready on its own. Take the **highest** tier any rule matches. When
unsure between two tiers, pick the higher one.

During the pilot, a human merges every PR. The tier decides whether the PR
opens as *ready for review* (the factory vouches for it) or as a *draft*
with a named question for the human.

## T0: docs only

Every changed file is Markdown under `docs/` (except `docs/adr/`) or
`README.md`, and no code, config or data changes.

- Reviewers: `review-conventions` only.
- The approver may return SHIP.

## T1: normal (the default)

Anything not matched by T0 or T2.

- Reviewers: all four (`review-correctness`, `review-security`,
  `review-tests`, `review-conventions`), in parallel.
- The approver may return SHIP.

## T2: a human must decide

Any of these paths changes:

| Path | Why |
|---|---|
| `.github/**`, `.pre-commit-config.yaml`, `Makefile` | CI, scheduler, hooks, the checks themselves |
| any `pyproject.toml`, `uv.lock` | dependencies; the deployed app installs the root project |
| `libs/jmi_core/jmi_core/schema/**`, `warehouse/**` | contracts and DDL; `SCHEMA_VERSION` |
| `libs/jmi_core/jmi_core/roles.py`, `dbt/jmi/macros/jmi_is_target_role.sql` | the one definition of a target role |
| `app/streamlit_app/agent.py`, `app/streamlit_app/db.py`, `app/streamlit_app/limits.py`, `app/tests/test_security.py` | the SQL agent's layers, read-only connection, LLM quota (ADR 0009, 0012) |
| `libs/jmi_core/jmi_core/warehouse.py`, `libs/jmi_core/jmi_core/settings.py` | connections and secrets handling |
| `enrichment/jmi_enrichment/prompts.py`, `enrichment/jmi_enrichment/providers.py`, `evals/thresholds.json` | prompts, model choice, the quality floor |
| `.streamlit/config.toml` | generated theme; deployment config |
| `docs/adr/**` | a decision that constrains future work |
| `CLAUDE.md`, `CONTRIBUTING.md`, `.claude/**` | the factory's own rules: it never approves changes to its guardrails |

Or the change, wherever it lives:

- needs an ADR (schema, dependency, stack choice, measurement contract);
- adds a paid service, an external call or a consumer of the Gemini quota;
- deletes, skips or loosens a test, a dbt test or an eval threshold;
- changes what `raw.*` stores or how `content_hash` / `canonical_job_id` are derived;
- changes what the live app shows about a real company (visa sponsorship, KvK);
- touches anything holding a secret or personal data.

Then:

- Reviewers: all four.
- The approver returns at most HUMAN, never SHIP. It still verifies findings
  and loops on fixes, so the human gets a clean change and one clear question.

## Always HUMAN, regardless of tier

- A finding the approver could neither confirm nor reject.
- Three fix rounds without a SHIP.
- The spec has open questions that change what gets built.
