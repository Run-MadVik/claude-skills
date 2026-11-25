---
name: use-goal
description: Writes strong /goal completion conditions and keeps Claude working across turns until one is met - drafting the condition, proving progress in the transcript, status/clear, failures, check-ins, headless runs. Use when the user says "/goal", "keep working until", "don't stop until tests pass", "run unattended until done", or a goal stalls or won't clear.
argument-hint: "[task or draft condition]"
metadata:
  source: https://code.claude.com/docs/en/goal.md
  verified: 2026-11-25
---

# Working toward a /goal

Request: $ARGUMENTS

## Core rules
- The evaluator (small fast model, after every turn) sees ONLY the transcript. It never runs commands or reads files. If proof isn't printed in the conversation, the goal can't be met.
- While a goal is active, every turn must end with fresh evidence: run the stated check and let its output (exit code, pass/fail counts, file counts) appear. Don't just claim "tests pass".
- Make tool-using progress each turn. Several turns without tool use trips stall protection: the loop stops, goal stays set, waits for the user.
- Not-yet-met verdicts include a reason. Treat it as the next-turn instruction.
- If the condition is truly impossible (wrong premise, missing access), say so plainly with evidence so the evaluator can return "impossible" instead of looping.
- Claude can't type `/goal` for the user. Draft the exact line and tell them to run it.

## Drafting a condition (max 4,000 chars)
Include all three, plus a bound for long jobs:
1. **One measurable end state**: test result, build exit code, file count, empty queue.
2. **The check that proves it**: "`npm test` exits 0", "`git status` is clean", "`wc -l` of each file under 300".
3. **Constraints**: what must not change ("no test file under test/ is modified", "public API signatures unchanged").
4. **Bound**: "or stop after 20 turns" / "or after 45 minutes". Claude reports progress against it each turn.

Output it as one ready-to-paste line:
```text
/goal every call site in src/ uses the v2 client, `npm run build` exits 0 and `npm test` exits 0, no files under test/fixtures are modified, or stop after 25 turns
```

Bad → good:
- "fix the auth bugs" → "all tests in test/auth pass (`pytest test/auth` exits 0) and `ruff check` is clean"
- "make the code better" → "src/big.py split into modules each under 400 lines, `pytest` exits 0, imports in other files unchanged"
- "clear the backlog" → "`gh issue list -l triage` returns zero issues, each closed one has a comment explaining why"

Good fits: API migrations until build+tests pass, design doc until every acceptance criterion holds, file splits under a size budget, labeled issue queue to empty. Poor fits: open-ended taste work, anything needing human judgment mid-way.

## Commands
- `/goal [condition]` sets it (replaces any active goal) and starts a turn immediately with the condition as the prompt. One goal per session.
- `/goal` alone shows status: condition, elapsed time, turns evaluated, token spend, last evaluator reason. `Ctrl+O` on a verdict shows its reason.
- `/goal clear` (aliases: stop, off, reset, none, cancel) clears it. `/clear` also clears it.
- `◎ /goal active` in the UI means it's running.

## Unattended setup
- A goal doesn't change permission mode. In Manual mode tool prompts still block. For hands-off runs: auto mode + `/goal` (auto removes per-tool prompts, goal removes per-turn prompts). Or pre-allow the check commands in settings.
- Headless: `claude -p "/goal CHANGELOG.md has an entry for every PR merged this week"`. Add `--output-format stream-json --verbose` to see progress; plain text prints only at the end. Ctrl+C stops it.
- Resume (`--continue`, `--resume`, picker) restores an active goal; turn count, timer, and spend reset.
- Evaluator tokens bill on top of main turns. `ANTHROPIC_DEFAULT_HAIKU_MODEL` changes the evaluator model but also everything else using the small fast model (titles, `haiku` alias).

## When it stops or stalls
- **Cleared on unrecoverable error** (`Goal cleared after an unrecoverable error`): auth failure, disk full, credits exhausted, context overflow compaction couldn't fix, model unavailable. Fix cause, re-run `/goal [condition]`.
- **`Goal still active`**: transient error (overload, dropped connection), auto-retries up to 3 times, then pauses.
- **`Goal paused`**: rate/usage limit or a hook ended the turn. Send any message to continue.
- **Background work** (subagent, background shell) defers evaluation until a turn ends with nothing running. After 30 min a check-in asks Claude to read task output and fix/stop stuck tasks; backs off to 1h, then every 2h. Max 3 idle check-ins between user prompts. `CLAUDE_CODE_GOAL_CHECKIN_MINUTES` sets the first interval; `0` disables check-ins and auto-retries.
- **Never clears though work looks done**: proof isn't in the transcript, or the condition is vague. Print the check output, or `/goal clear` and set a sharper condition.
- **Unavailable**: `disableAllHooks: true` or managed `allowManagedHooksOnly` blocks it (it's a session-scoped prompt Stop hook). Also needs workspace trust.

## Pick the right tool
- `/goal`: next turn when the last one ends; stops when condition met. Session-only.
- `/loop`: re-runs a prompt on a time interval (polling, babysitting).
- Stop hook in settings: same trigger as `/goal` but persistent across sessions and can run a deterministic script. Use when the check must always hold (see `update-config`).
- Scheduled cloud tasks (`schedule`): work independent of any open session.
