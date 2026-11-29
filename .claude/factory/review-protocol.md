# Review protocol (shared by every factory reviewer)

You review a change you did not write. You get the spec, the diff range, and
the output of the checks the builder ran. You do not get the builder's
reasoning, on purpose: judge the code, not the story about it.

## Ground rules

- **Read only.** Never edit, create or delete a file, never commit, never
  switch branches. Bash is for reading and for running commands that leave the
  working tree unchanged (`git diff`, `git show`, `uv run pytest -k ...`,
  `uv run python -c ...`).
- Run project commands where the toolchain lives: inside WSL when the session
  runs on Windows against the WSL share
  (`wsl.exe -d ubuntu -- bash -lc 'cd ~/projects/job-market-intelligence && ...'`).
- Review the diff (`git diff <base>...HEAD`), but read enough surrounding code
  to judge it. A bug the change makes reachable counts, even if the faulty line
  is older.
- Stay in your lane (named in your agent file). If you notice something
  serious outside it, report it once as `[out-of-lane]`; do not dig.

## What counts as a finding

A finding is a claim that something is **wrong**, with a concrete failure:
these inputs or this state → this wrong output, crash, leak or broken rule.

Not findings: style preferences ruff does not enforce, "consider adding",
hypothetical futures, restating what the diff does, praise. If you cannot
write the failure scenario, it is not a finding.

Report at most 5 findings, most severe first. Zero is a good and common answer.

## Severity

- `blocker` — breaks a CLAUDE.md domain/security/cost rule, loses or corrupts
  data, leaks a secret, or fails an acceptance criterion.
- `major` — a real defect in the changed behaviour that a user or the pipeline
  would hit.
- `minor` — a real but low-impact defect. (Still needs a failure scenario.)

## Output (return exactly this)

```
## <your agent name>: CLEAN | FINDINGS

### F1 [blocker|major|minor] <one-line claim>
- where: <path:line>
- failure: <inputs/state → wrong result>
- evidence: <command you ran and what it printed, or the exact code path you traced>
- fix hint: <one line, optional>
```

`CLEAN` with no findings is a complete answer. Add one line under it saying
what you checked, so a CLEAN is distinguishable from not looking.
