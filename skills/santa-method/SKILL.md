---
name: santa-method
description: Dual independent review gate. Two fresh kit:agent-evaluator subagents grade the same output against the same rubric, both must PASS, fix and re-review up to 3 rounds, then escalate to the human. Use when the user says "santa this", "double-check before shipping", "get two independent reviews".
argument-hint: "[what to verify, e.g. a file, PR diff or the last answer]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  verified: 2026-11-25
---

# Santa method: check it twice

Target: $ARGUMENTS

A reviewer that shares the generator's context shares its blind spots. Subagents start in their own context window, so two of them, prompted separately, give independent reviews.

## When it's worth it
Semantic correctness that tests can't check: docs and published text, API/version claims, migration plans, prompts and tool schemas, code shipping without human review. Run deterministic checks (tests, ruff, pyright, tsc) first; Santa does not replace them. Skip it for drafts and exploration. Cost is roughly 2 reviewer runs per round.

## Steps
1. **Freeze inputs.** Write down the original request (spec) and the exact deliverable (paths, git range, or the text). Reviewers get both, nothing else from this conversation.
2. **Write the rubric.** 4-8 criteria, each with an objective pass condition. Always include: factual accuracy (every API, flag, version, path exists), completeness against the spec, internal consistency, and no fabricated references. Add domain criteria (e.g. "migration is backward compatible with the running code", "no secret in diff"). No taste criteria.
3. **Spawn two reviewers in parallel** in one message: two Agent calls with `subagent_type: "kit:agent-evaluator"`, identical prompts containing spec, deliverable and rubric, and the line "Rubric mode. You have not seen any other review." Do not tell either about the other's result.
4. **Gate.** PASS only if both verdicts are PASS. If one reviewer flags an issue, treat it as real unless you can show with evidence (command output, file content) that it's wrong.
5. **Fix.** Merge and dedupe critical issues from both. Fix only those; no unrequested refactors. Suggestions are optional.
6. **Re-review with fresh reviewers.** Spawn two new evaluators (never resume the old ones: prior rounds anchor them). Same rubric, updated deliverable.
7. **Stop** at PASS, or after round 3. At the cap, stop and hand the human the remaining issues and what each fix attempt changed. Don't loosen the rubric to get a pass.

## Report
```
Santa: PASS after N round(s) | ESCALATED after 3 rounds
Rubric: <criteria, one line each>
Round 1: A=<PASS|FAIL> B=<PASS|FAIL> — issues: <deduped list>
...
Fixed: <what changed per round>
Open (if escalated): <issue, which reviewer, why unresolved>
```

## Notes
- Reviewer agreement is a rubric-quality signal: if the two keep flagging disjoint things, criteria are too vague. Tighten them before round 2.
- Both reviewers can miss the same thing. For irreversible or high-stakes output, add a human spot-check even after PASS.
- Large batches: run Santa on a sample (about 10-15%, at least 5 items); if failures share a cause, fix the cause across the batch and re-sample.
