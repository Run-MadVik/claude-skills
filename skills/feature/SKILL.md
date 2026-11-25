---
name: feature
description: Two-phase feature workflow - writes a grounded plan file to .claude/plans/, stops for approval, then implements step by step running each step's validation. Use when the user says "/kit:feature", "build this feature end to end", "plan and implement", "PRP".
argument-hint: "[feature description | path/to/.claude/plans/slug.md]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/skills.md
  also: https://code.claude.com/docs/en/sub-agents.md
  verified: 2026-11-25
---

# Feature: plan file, approval, validated implementation

Input: $ARGUMENTS

If the input is an existing `.claude/plans/*.md` file, skip to Phase 2 with it. Empty input: ask what to build and stop.
For long multi-session work, claude-mem `/claude-mem:make-plan` + `/claude-mem:do` is the alternative; don't run both.

## Phase 1: plan file (no source edits)
1. Explore first (tokensave_context / tokensave_search if available, else Grep/Read). Find the closest existing feature to copy.
2. Write `.claude/plans/<slug>.md` in the project (slug = kebab-case, under 40 chars; create the dir). Sections:
   - **Goal**: 2-3 sentences; **Out of scope**: bullets.
   - **Patterns to mirror**: table of category (naming, errors, logging, data access, DI/settings, tests) -> `path:line` -> one-line pattern. Only real references you opened. If none exist, write "none found", never invent one.
   - **Files to change**: path, CREATE/UPDATE/DELETE, why.
   - **Steps**: numbered; each has Action, Mirror (`path:line`), and **Validate**: one exact command that fails before the step and passes after (a targeted `pytest path::test`, `manage.py makemigrations --check`, `tsc --noEmit`, a curl against the dev server).
   - **Acceptance criteria**: checkboxes, each observable (a command's output, a response body), not "works well".
   - **Risks**: migrations, API contract changes, async/sync boundaries, env/config needed.
3. Print the path and a 10-line summary. Stop: **Waiting for approval: proceed, modify, or stop?** No source edits before an explicit yes.

## Phase 2: implement (after approval)
1. Git check: on the default branch with a dirty tree, stop and ask. On the default branch with a clean tree, propose `git switch -c feat/<slug>` and wait.
2. For each step in order:
   - Open the Mirror reference before writing.
   - Implement; for behavior changes write the test first and show it failing.
   - Run the step's Validate command. Show the command and the tail of its output.
   - Fails: fix before the next step. Two failed fix attempts on the same step: stop, report what you learned, ask.
   - Tick the step in the plan file (`- [x]`). Record any deviation under a **Deviations** section: what changed and why.
3. Never weaken a Validate command or acceptance criterion to make it pass. Ask instead.
4. Finish with `/kit:verify` and tick acceptance criteria only with evidence printed in this session.

## Report
Plan path, steps done/total, deviations, final verify table, anything left unchecked.
