---
name: plan
description: Delegates planning to the kit:planner subagent, presents the plan, and waits for explicit approval before any edit. Use when the user says "/kit:plan", "plan this first", "make a plan before coding", "how would you implement X".
argument-hint: "[feature, change or path/to/spec.md]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/skills.md
  also: https://code.claude.com/docs/en/sub-agents.md
  verified: 2026-11-25
---

# Plan before touching code

Request: $ARGUMENTS

## Hard gate
- Make NO edits (Write, Edit, NotebookEdit, file-writing Bash, git commits) until the user replies with an explicit yes/proceed. "Looks interesting" is not approval.
- The gate holds for the rest of this conversation, not just this turn: this skill's text stays in context.

## Steps
1. Empty request: ask what to plan and stop. A path: pass the file to the planner as the source of requirements.
2. Spawn the `kit:planner` subagent (Agent tool, subagent_type `kit:planner`) with the request, the repo root and any constraints the user stated. If that agent type is unavailable, plan inline with the same output shape and say so in one line.
3. Present the plan as returned. Do not pad it. Check it has, and ask the planner again (or fill in) if it lacks:
   - Requirements restated, with open questions listed separately
   - Steps naming concrete files (`path:line` for patterns to mirror)
   - A validation command per step
   - Risks, and what is explicitly out of scope
4. End with exactly: **Waiting for confirmation: proceed, modify, or stop?**
5. On "modify", revise (re-spawn the planner with the delta for non-trivial changes) and gate again.

## After approval
- Small change: implement directly, then run `/kit:verify`.
- Multi-step feature that needs a durable plan file and per-step validation: suggest `/kit:feature` instead.
- Long multi-phase work spread over sessions: claude-mem `/claude-mem:make-plan` then `/claude-mem:do` already covers it; don't duplicate it here.
