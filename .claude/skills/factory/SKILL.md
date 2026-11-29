---
name: factory
description: Run one task through the software factory - spec, build, four parallel fresh-context reviewers, a verifying approver, and a risk-based human gate - ending in a pull request. Use when the user types /factory with an issue number, an error, or a task description.
---

# /factory

Input: `$ARGUMENTS`, a GitHub issue (`#12` or a URL), a pasted production
error, or a one-line task. You, the main session, are the **builder** and the
**orchestrator**. The subagents judge; only you edit files.

Run project commands where the toolchain lives: inside WSL when this session
runs on Windows against the WSL share
(`wsl.exe -d ubuntu -- bash -lc 'cd ~/projects/job-market-intelligence && ...'`).

Never merge a PR, enable auto-merge, force-push, or push to `main`.

## 0. Intake

- Resolve the input: `gh issue view <n> --comments` for an issue; for an
  error, find where it is raised before going further.
- Note the start time. Create the run log
  `.claude/factory/runs/<YYYY-MM-DD>-<slug>.md` from
  `.claude/factory/run-log-template.md` (the `runs/` folder is git-ignored).
- The working tree must be clean apart from untracked local files. If not, stop and ask.

## 1. Spec

Spawn `factory-spec-writer` with the input verbatim. Paste its spec into the
run log.

- If **Open questions** has anything that changes what gets built: stop and
  ask the user now. This is the cheapest human gate in the factory.
- If the spec proposes a split: tell the user and run only the first part.

## 2. Build

- `git switch main && git pull --ff-only && git switch -c <branch from the spec>`.
- For each acceptance criterion, write or extend the proving test first when
  that is practical, then the code.
- Follow `CLAUDE.md` and `CONTRIBUTING.md`. Commit in small Conventional
  Commits whose body says why.
- Run `make check`. Also run the dbt CI build if `dbt/` changed and
  `make evals` if `enrichment/` or `evals/` changed (exact commands in
  `CLAUDE.md`). Keep the last ~40 lines of each output for the reviewers.
- Do not hand off to review with a failing check. Fix it first, or, if it is
  outside the spec, stop and tell the user.

## 3. Review (parallel)

Read the tier in the spec and `.claude/factory/risk-policy.md`:

- **T0:** spawn `review-conventions` only.
- **T1 / T2:** spawn `review-correctness`, `review-security`, `review-tests`
  and `review-conventions` **in one message, so they run in parallel**.

Give each reviewer exactly this, and nothing about how or why you built it:

```
Spec: <path of the run log, section "Spec">
Base: <merge-base of main and HEAD>   Diff: git diff <base>...HEAD
Checks run: <command → pass/fail, last lines of output>
```

## 4. Approve

Spawn `factory-approver` with the spec, the base, the tier, the check output,
the round number, and every reviewer report verbatim. Paste its decision into
the run log.

- **FIX:** fix exactly the fix list, commit, re-run the checks, then re-run
  only the reviewers that had confirmed findings, then the approver again with
  the next round number. Round 3 is the last.
- **HUMAN** or **SHIP:** go to step 5.

## 5. Deliver

- Ask the user before pushing, unless the original request said to push.
  Then `git push -u origin <branch>` and `gh pr create`:
  - SHIP → a ready PR.
  - HUMAN → `gh pr create --draft`, with the approver's question as the
    first line of the body.
- PR body: the spec's Problem and Goal; the acceptance criteria, each with its
  proof; the tier; a review summary (`n reported → n unique → n confirmed`,
  and what was fixed); the approver's "Notes for the PR". End with the
  attribution line the session requires.
- Finish the run log: end time, rounds, counts, decision, PR link. Leave the
  "Human verdict" section for the user to fill after they review the PR.
- Report to the user in three lines: what changed, the decision, the PR link.
