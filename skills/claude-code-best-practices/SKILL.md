---
name: claude-code-best-practices
description: Claude Code working practices from the official best-practices guide - verify with a real check, specific prompts, lean CLAUDE.md, hooks for must-hold rules, cost and context control, steering, unattended runs. Use on any coding task in Claude Code, and when setting up CLAUDE.md, hooks, permissions, subagents, effort, or headless runs.
metadata:
  source: https://code.claude.com/docs/en/best-practices.md
  verified: 2026-11-25
---

# Claude Code best practices

## Every task
- Know what "done" looks like before starting. If the user didn't say, infer the pass/fail check (test, typecheck, lint, build exit code, screenshot) and run it.
- Report evidence, not claims: the command and its output. Never say "tests pass" without having run them.
- If a check exists in CLAUDE.md, run that exact command. Prefer single-test-file runs while iterating.
- Ask (or interview the user) only for what the repo can't tell you: decisions, deploy steps, required env vars, preferences between reasonable approaches.
- Follow existing patterns in the repo; no new libraries unless asked. Don't copy patterns from code flagged as legacy.
- Prefer CLIs (`gh`, `--help` for unfamiliar tools) over guessing APIs.
- After two failed attempts at the same fix, stop, state what was learned, and suggest `/clear` + a rewritten prompt instead of a third patch.
- Code review (self or subagent): correctness gaps against the spec only; skip style.

## Instructions: deterministic vs not
- Prompt, CLAUDE.md, skills = guidance Claude may judge inapplicable.
- Hooks, `deny` rules, managed settings = enforced. Anything "always"/"never" with no exceptions goes there (e.g. never read `.env`, always format after edit, never touch `migrations/`).
- Rule keeps getting missed in CLAUDE.md -> the file is too long or it belongs in a hook. Emphasis ("IMPORTANT") is fine on the one rule that keeps getting skipped; on many lines it stops working.
- Keep the enforced set small; delete hooks that only encode preferences.

## Writing CLAUDE.md
Include only what Claude can't find by reading the repo or wouldn't go look for:
- Exact verify commands (install, test, single test file, typecheck, lint).
- Misleading code: live dirs that look dead, old patterns not to copy.
- Repo-external decisions (error helpers, deploy process, migration review).
- Anything corrected twice.
Leave out architecture/file layout. Aim well under 200 lines. Personal prefs -> `CLAUDE.local.md` (gitignored). Path-specific rules -> `.claude/rules/<name>.md` with `paths:` frontmatter. Procedures -> skills; side-effect ones get `disable-model-invocation: true`.

## Enforcement recipes
- Stop hook (typecheck before finishing): command `pnpm tsc --noEmit 1>&2 || exit 2`. Exit 2 blocks the stop; stderr is fed back. Cap of 8 consecutive blocks (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`).
- Formatter: `PostToolUse`, matcher `Edit|Write`, `f=$(jq -r '.tool_input.file_path') && npx prettier --write --ignore-unknown "$f"`.
- Path block: `PreToolUse` hook exiting 2 for the protected path.
- Real enforcement uses `command`/`http`/`mcp_tool` hooks with `onFailure: "block"`; `prompt`/`agent` hooks aren't deterministic.
- Permissions in `.claude/settings.json`: `allow`, `ask` (e.g. `Bash(git push *)`), `deny` (e.g. `Read(./.env)`). `deny` holds in every mode but matches tool calls, not intent; a script can still open the file. Pair with `/sandbox` for sensitive work.
- `autoMode` config lives only in `~/.claude/settings.json`; always keep `"$defaults"` in each list.

## Cost, effort, context
- Thinking depth = `/effort` (low for fast back-and-forth, high/xhigh for subtle bugs or schema changes, max only for hard unattended work). `ultrathink` for one hard turn. "think hard"/"be thorough" are just text.
- Subagents cost tokens and don't make answers smarter. Use for parallel independent work, noisy output (full test runs, wide searches), or fresh-eyes review. Ask for short summaries; use `model: haiku` and `tools: Read, Grep, Glob` for simple read-only jobs.
- Suggest `/clear` between unrelated tasks, `/compact [focus]` when needed, `/usage` when cost is a concern. Background `/loop`/goals keep spending.
- Disable unused MCP servers.

## Steering
- `Esc` to stop drift; `/rewind` (or Esc twice) to roll back code/conversation; checkpoints don't restore Bash-made changes, so git still matters.
- `/btw` for side questions; `/rename` + `claude --resume [name]` to pick up later.
- `/goal [condition]` or a Stop hook for long runs that might end early; `continue` if a run stops short. Don't use "keep going"/"don't be lazy" prompts.

## Unattended / scripted runs
Before any unattended run, confirm: done criteria, self-check, scope (permissions, sandbox, worktree, one pushable branch), stops (`--max-turns`, `--max-budget-usd`), and human sign-off on merge/deploy.
- `claude -p` for one-shot; `--bare` skips hooks/skills/MCP/CLAUDE.md (don't use when hooks are needed). `--allowedTools` + `--permission-mode dontAsk` to constrain. `--output-format json|stream-json`.
- Trial a batch on 3 items, fix the prompt, then run the rest.
- Parallel work: one worktree per task (`claude -w [name]`, `.worktreeinclude` for gitignored files, `/batch` for large migrations). Clean `-p --worktree` runs with `git worktree remove`.
- Scheduled/cloud tasks (`/loop`, `/schedule`): protect `main` with a branch rule first; watch the first runs.
