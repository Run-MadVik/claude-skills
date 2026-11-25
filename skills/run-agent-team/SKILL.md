---
name: run-agent-team
description: Plans, launches, steers and shuts down Claude Code agent teams (a lead session plus teammate sessions sharing a task list and messaging each other). Use when the user says "agent team", "spawn teammates", "parallel Claude sessions", "have agents debate/review", or wants several sessions coordinated on one task.
argument-hint: "[task to split across teammates]"
metadata:
  source: https://code.claude.com/docs/en/agent-teams.md
  verified: 2026-11-25
---

# Run an agent team

Task: $ARGUMENTS

## Rules
- Teams cost far more tokens than one session (each teammate is a full instance). Use one only when teammates must share findings, challenge each other, or own separate parts. Otherwise: one session, subagents (result-only workers), cross-session messaging between sessions you run yourself, or `orchestrate-workflows` (mass fan-out).
- Good fit: multi-angle research/review, competing debug hypotheses, new feature split by layer (frontend/backend/tests), separate modules. Bad fit: sequential steps, same-file edits, tightly dependent work, routine tasks.
- Each teammate owns a disjoint set of files. Two teammates on one file = overwrites.
- Teammates get CLAUDE.md, MCP servers and skills, but NOT the lead's chat history. The spawn prompt is their only context.
- Start with 3-5 teammates and 5-6 self-contained tasks each. Three focused beat five scattered.
- Lead coordinates and synthesizes; it does not implement while teammates work.

## Steps
1. **Check it's enabled.** `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` (shell or `"env"` in settings.json). Interactive sessions only; `-p`/SDK runs never spawn teammates. If missing, tell the user how to set it; don't edit settings without asking.
2. **Decide team vs not** using Rules. If not a fit, say so in one line and use the cheaper option.
3. **Design the team.** For each teammate: a name, a role, owned files/dirs, the deliverable, and how it reports. Prefer a research/review pass before parallel implementation. Reuse a subagent definition as a role when one fits ("using the security-reviewer agent type"). Pick a cheaper model for grunt work ("Use Sonnet for each teammate").
4. **Write spawn prompts** that stand alone: goal, paths, constraints, what's ruled out, done-criteria, and who to message with findings. Name teammates so later messages hit them.
5. **Reduce prompts first.** Teammate permission requests surface in the lead; pre-approve common commands in permission settings. Teammates inherit the lead's permission mode at spawn, except `dontAsk` (can't set per teammate at spawn).
6. **Launch** in natural language, explicitly saying "agent team" (otherwise plain subagents may appear). For risky changes, put the lead in plan mode first so teammates plan read-only before implementing. The lead session auto-approves their plans without review, so this is a pause, not a review gate.
7. **Steer.** Watch the task list (Ctrl+T), message stuck teammates, reassign blocked tasks, mark tasks complete if a teammate forgot. If the lead starts doing the work: "Wait for your teammates to complete their tasks before proceeding." If it declares done early, tell it to keep going.
8. **Synthesize** teammates' results into one answer; resolve disagreements with evidence, not majority.
9. **Shut down** each teammate by name ("Ask the researcher teammate to shut down"). Split-pane leftovers: `tmux ls`, `tmux kill-session -t [name]`.

Prompt patterns, controls, hooks and limits: [reference.md](reference.md).
