# Agent factory (pilot)

An experiment in moving from chatting with a coding agent to a repeatable
pipeline: a task goes in, a reviewed pull request comes out, and a human is
asked only where the risk policy says a human must decide.

```
input (issue / error / task)
  → factory-spec-writer      spec with testable acceptance criteria and a risk tier
  → builder (main session)   tests + code + make check, Conventional Commits
  → 4 reviewers in parallel  correctness · security · tests · conventions
  → factory-approver         verifies each finding, decides SHIP / FIX / HUMAN
      FIX   → back to the builder (3 rounds at most)
      SHIP  → ready PR
      HUMAN → draft PR with one question for the human
```

A human merges every PR during the pilot.

## Why it is shaped this way

- **The spec comes first.** Most bad agent output comes from vague intent.
  Each acceptance criterion names a machine-checkable proof.
- **Reviewers start with a fresh context.** They see the spec and the diff,
  never the builder's reasoning, so they judge the code rather than the story.
- **Each reviewer has a lane.** Four narrow reviewers catch more than one
  broad one. The lanes map onto what this repo can get wrong: the domain
  rules, the public-repo and zero-cost rules, the evidence, and the written
  conventions.
- **The approver assumes every finding is false.** A finding counts only if
  it reproduces or traces. Without that step, parallel reviewers bury the
  human in noise.
- **Risk sets the gate.** Docs get one reviewer. CI, dependencies, contracts,
  the SQL agent's security layers, prompts, eval thresholds and the factory's
  own rules always reach a human, however clean the review is.

## Files

| File | Role |
|---|---|
| `.claude/skills/factory/SKILL.md` | the `/factory` pipeline |
| `.claude/agents/factory-spec-writer.md` | input → spec |
| `.claude/agents/review-*.md` | the four reviewers |
| `.claude/factory/review-protocol.md` | the reviewers' shared rules and output format |
| `.claude/agents/factory-approver.md` | verify findings, decide |
| `.claude/factory/risk-policy.md` | tiers T0 / T1 / T2 |
| `.claude/factory/run-log-template.md` | per-run metrics (logs are git-ignored) |

## Running it

In Claude Code, at the repo root:

```
/factory #<issue number>
/factory the Overview page crashes when the corpus is empty
```

## What the pilot measures

For each run, the run log records the time to a PR, the fix rounds, and each
reviewer's findings as reported, confirmed and rejected. After reviewing the
PR, the human adds whether they would have merged it as delivered and what
the factory missed. After 3 to 5 runs, those numbers decide whether to keep
the factory, trim it (for example, drop a reviewer that never confirms
anything), or drop it.

## Not in the pilot

- Running tasks in parallel (one git worktree per run).
- Triggering from GitHub issues in CI. That would need the Anthropic API,
  which is a paid service, so ADR 0005 requires an ADR first.
- Auto-merging SHIP decisions.
