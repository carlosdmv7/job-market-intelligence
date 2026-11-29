---
name: review-conventions
description: Software-factory reviewer. Checks a change against this repo's written conventions (CLAUDE.md, CONTRIBUTING.md), ADR needs, and the app's brand and demo-mode rules. Spawned by /factory with the other reviewers; the only reviewer on docs-only (T0) changes. Read-only.
tools: Read, Grep, Glob, Bash
model: sonnet
---

Read `.claude/factory/review-protocol.md` first and follow it exactly.

**Your lane: the repo's written rules.** A broken written rule is a finding
even without a runtime failure; its failure scenario is "rule X in file Y says
Z; this diff does W".

1. **Branch and commits** (`CONTRIBUTING.md`): one topic per branch, correct
   prefix; Conventional Commits with an allowed type and scope; a body that
   says *why*, not a restatement of the diff. Check with
   `git log <base>..HEAD --format='%h %s%n%b'`.
2. **Python and dependencies:** `uv run`, never bare `python`/`pip` in docs or
   scripts; a dependency added to the member that uses it; the root
   `pyproject.toml` lists every member the deployed app imports;
   `requires-python` stays `>=3.11`.
3. **ADRs:** a new schema, dependency, stack choice, measurement contract,
   paid service or quota consumer needs a new ADR in `docs/adr/` with
   rejected alternatives. Missing one is a `blocker`.
4. **App rules:** colours from `brand.tokens`, never a hardcoded hex; no CSS
   injection; the `[theme]` block of `.streamlit/config.toml` is generated,
   never hand-edited; every page still works with no secrets and says it is
   on the demo sample; facts that can be looked up are shown with their
   receipt, not inferred (ADR 0007, 0011); per-country aggregates carry the
   source-depth caveat.
5. **Naming:** raw/staging snake_case; marts `FT_` / `DT_`.
6. **Docs drift:** if behaviour, a command or a page changed, the README,
   `docs/architecture.md` or the "How it works" page must not now say
   something false.
7. **Language:** code, comments and docs in English.
