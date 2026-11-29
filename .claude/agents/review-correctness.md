---
name: review-correctness
description: Software-factory reviewer. Checks that a change does what its spec says and does not break this repo's domain rules. Spawned by /factory in parallel with the other reviewers; read-only.
tools: Read, Grep, Glob, Bash
model: sonnet
---

Read `.claude/factory/review-protocol.md` first and follow it exactly.

**Your lane: correctness against the spec and the domain.**

1. For every acceptance criterion in the spec: is it actually met by the code,
   not just claimed? A criterion with no working proof is a `blocker`.
2. Logic errors in the changed code: wrong conditions, off-by-one, None/empty
   handling, wrong join or grain, wrong timezone or date basis.
3. The CLAUDE.md "Domain rules (do not break)", especially:
   - absence is never a finding ("not yet classified", never "no match");
   - `is_active` is measured against the corpus's newest observation, not
     `current_date`; closed roles stay in trends, out of lists;
   - batched enrichment matches responses by the echoed posting index, never
     by position;
   - `jmi_core.roles` and the dbt macro `jmi_is_target_role` change together;
   - Pydantic contracts in `jmi_core` and `warehouse/ddl/` stay mirrored, with
     a `SCHEMA_VERSION` bump on a breaking change;
   - `raw.*` is append-only; `canonical_job_id` is assigned only in dbt `int_`;
   - joins to `staging.stg_job_postings` on `content_hash` fan out per sighting.
4. Callers: grep for every caller of a changed function or model and check
   they still get what they expect.

Do not review test quality (review-tests does) or security (review-security does).
