---
name: harness-audit
description: Runs the kit:harness-optimizer subagent over the current repo's Claude Code setup and returns a prioritized scorecard and proposed fixes, applying nothing without confirmation. Use when the user says "/kit:harness-audit", "audit my Claude setup", "is my CLAUDE.md/hooks/skills config any good".
argument-hint: "[optional scope: all|claude-md|settings|hooks|skills|agents|mcp]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  also: https://code.claude.com/docs/en/skills.md
  verified: 2026-11-25
---

# Harness audit

Scope: $ARGUMENTS (empty = all).

## Steps
1. Spawn `kit:harness-optimizer` (Agent tool, subagent_type `kit:harness-optimizer`) on the repo root with the scope. If that agent type is unavailable, say so and stop rather than improvising a rubric.
2. It audits project-level config only unless the user asks for user-level: `CLAUDE.md` / `CLAUDE.local.md` / `.claude/rules/`, `.claude/settings.json` (permissions, hooks, env), `.claude/agents/`, `.claude/skills/`, `.mcp.json`, plus CI that runs Claude (`.github/workflows/*claude*`).
3. Present its output. Required shape (ask it again if missing):

```
| Area | Score 0-3 | Top issue (path:line) |
|---|---|---|
Fixes, priority order:
1. [high|medium|low] path - problem - proposed change (diff or exact lines) - why it matters
```

4. End with: **Apply which fixes? (numbers, all, or none)**. Make no edits until the user picks.
5. Apply only the chosen fixes. For skill or hook changes, lint/test after (`python3 scripts/lint-skills.py <dir>` if present; for a hook, pipe a sample JSON event into the script and show the exit code).

## Never
- Edit `~/.claude/` or any settings file without the user picking that fix.
- Loosen a `permissions.deny` rule or remove a hook as a "fix" without saying exactly what protection is lost.
