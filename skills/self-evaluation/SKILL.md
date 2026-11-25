---
name: self-evaluation
description: Scores your own finished deliverable on accuracy, completeness, clarity, actionability and conciseness with cited evidence, then fixes quick gaps. Use after a multi-file change, a design doc or a long debugging session, or when the user asks "rate yourself", "how good was that".
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  verified: 2026-11-25
---

# Self-evaluation

A reflection pass on a finished deliverable, not a gate. Skip it for one-line answers and trivial edits.

## Steps
1. **Collect:** the user's original request (reread it, including later corrections), your final deliverable, and the tool output that proves anything (test runs, exit codes, lint, grep).
2. **Score each axis 1-5, one at a time.** Don't decide an overall feeling first and back-fill.
   - Accuracy: are claims, names, flags and code correct? Grep or run to check, don't recall.
   - Completeness: every explicit requirement met? List any missed. Don't penalize what wasn't asked.
   - Clarity: could the user follow it in one read?
   - Actionability: exact commands, paths, diffs; nothing left as "you should".
   - Conciseness: no filler, repetition or restating the question.
3. **Evidence rule.** A score under 5 names the exact gap (quote, path:line, missing item). A 5 names the proof that earned it (e.g. "`uv run pytest` 42 passed"). "All good" is not evidence.
4. **Act.** Any axis at 3 or below: fix it now if it takes under a minute (missing path, unverified claim you can check). If it needs rework, say so plainly with the specific fix and expected effect.

## Output (append to the deliverable, keep it short)
```
Self-check: Acc N · Comp N · Clar N · Act N · Conc N (avg N.N)
- <lowest axis>: <gap> -> <fixed now | needs: ...>
Would the user agree? <yes/no, one line>
```

## Anti-patterns
- Straight 5s with no evidence. If you found no gap, ask what would annoy the user, and look again.
- Re-arguing a design choice the user already made.
- Taste dressed as evidence ("I don't like decorators").
- For an independent grade rather than self-grading, delegate to the kit:agent-evaluator subagent instead.
