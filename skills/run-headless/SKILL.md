---
name: run-headless
description: Runs Claude Code non-interactively with claude -p (stdin piping, JSON/stream-json output, --json-schema, tool allowlists, dontAsk, budgets, --bare, resume) and in GitHub Actions. Use when the user says "claude -p", "headless", "run Claude in a script", "in CI", "GitHub Action", or "@claude on PRs".
metadata:
  source: https://code.claude.com/docs/en/headless.md
  verified: 2026-11-25
---

# Run Claude Code headless

## Canonical shapes

```bash
# One-shot, pre-approved tools
claude -p "Find and fix the bug in auth.py" --allowedTools "Read,Edit,Bash"

# Pipe in, redirect out
cat build-error.txt | claude -p 'explain the root cause of this build error' > output.txt

# Scripted/CI: skip local config discovery, needs ANTHROPIC_API_KEY
claude --bare -p "Summarize README.md" --allowedTools "Read"

# Locked-down CI: deny anything that would prompt
claude -p "run the test suite" --permission-mode dontAsk --allowedTools "Bash(npm test)" "Read"

# JSON result, then pull fields
claude -p "Summarize this project" --output-format json | jq -r '.result'

# Schema-validated output lands in .structured_output
claude -p "Extract the main function names from auth.py" --output-format json \
  --json-schema '{"type":"object","properties":{"functions":{"type":"array","items":{"type":"string"}}},"required":["functions"]}' \
  | jq '.structured_output'

# Multi-step: capture the session ID, then resume it
session_id=$(claude -p "Start a review" --output-format json | jq -r '.session_id')
claude -p "Continue that review" --resume "$session_id"
```

## Batch fan-out (from best-practices.md)

```bash
for file in $(cat files.txt); do
  claude --bare -p "Migrate $file to the new logger API and commit. Reply OK or FAIL." \
    --allowedTools "Read,Edit,Bash(git add *),Bash(git commit *)" \
    --permission-mode dontAsk \
    --max-turns 20
done
```
- A run that hits `--max-turns` exits with an error instead of replying OK/FAIL.
- Try it on three files first, fix the prompt, then run the rest.
- `--permission-mode auto` also works with `-p`: a classifier block denies that one action and the run continues.

## Footguns

- **Permissions default to deny.** From v2.1.302, `-p` starts in Manual mode when nothing sets a mode; a call that needs approval is denied unless `--allowedTools`, a `PermissionRequest` hook, or `--permission-prompt-tool` approves it.
- **`dontAsk` still denies some allowed things:** `AskUserQuestion`, MCP tools marked `requiresUserInteraction`, org-`ask` connector tools and network-path reads are denied even when an allow rule matches.
- **Rule spacing matters:** `Bash(git diff *)` matches `git diff` with or without args; `Bash(git diff*)` also matches `git diff-index`.
- **`--allowedTools` approves, `--tools` restricts.** `--tools` does not affect MCP tools; use `--disallowedTools "mcp__*"`. A bare name in `--disallowedTools` removes the tool; a scoped rule like `Bash(rm *)` only denies matching calls.
- **Without `--bare`, `-p` runs untrusted repo config:** project `.claude/settings.json` hooks and `.mcp.json` servers run with no trust dialog.
- **`--bare` never reads OAuth/keychain**: set `ANTHROPIC_API_KEY` (or `apiKeyHelper` via `--settings`). Hooks do not run in bare mode even if passed via `--settings` or a plugin.
- **Check `structured_output` exists** before using it: a run that ends without valid structured output (e.g. Claude declined) has no such field.
- **Invalid flag** errors go to stderr before the run; failures inside the run (e.g. missing auth) print as the result on stdout. Exit code is non-zero on failure; SIGTERM exits 143 and records no result for the turn.
- **Piped stdin is capped at 10MB**; over that, write a file and reference its path.
- **`--continue` cost/budget:** `total_cost_usd` on a resumed run is the whole conversation's total; spend restored from earlier runs does not count toward `--max-budget-usd`.
- **`--max-budget-usd` can be overshot**: spend can pass the cap, leave headroom. Subagent spend counts.
- **System prompt flags are recorded on the first request**: passing different text on `--continue`/`--resume` takes effect only after compaction or in a new conversation. Use `--system-prompt-snapshot off` to rebuild each request.
- **`--system-prompt` replaces everything**, including tool guidance, safety instructions and the git status snapshot. Prefer `--append-system-prompt`.
- **Run waits for background work** after the turn ends, idle cap 10 minutes (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`, `0` = no cap). A subagent command that backgrounds at its timeout can let the run exit 0 early; raise `BASH_DEFAULT_TIMEOUT_MS`.
- **Bad `--mcp-config` entries are skipped silently** in CI (no stderr warning when stderr is captured); fail on a non-empty `mcp_server_errors` in the `system/init` event.

## Key flags

| Flag | Notes |
| - | - |
| `-p`, `--print` | Non-interactive. Rejects `--bg` |
| `--output-format` | `text` (default), `json`, `stream-json` |
| `--input-format` | `text`, `stream-json` |
| `--json-schema` | Print mode only; result in `structured_output` |
| `--permission-mode` | `default`/`manual`, `acceptEdits`, `plan`, `auto`, `dontAsk`, `bypassPermissions` |
| `--permission-prompts none` | Deny instead of waiting on a permission host (v2.1.259+) |
| `--max-turns` | Print mode only. No limit by default |
| `--max-budget-usd` | Print mode only. Client-side estimate |
| `--continue`, `-c` / `--resume`, `-r` | `-p --continue` includes `-p`/SDK sessions; `--resume` takes ID, name, or `.jsonl` path |
| `--no-session-persistence` | Print mode only; session cannot be resumed |
| `--append-system-prompt[-file]` / `--system-prompt[-file]` | Append vs replace |

Stream tokens: `--output-format stream-json --verbose --include-partial-messages`.

## GitHub Actions essentials

- Quick setup: run `/install-github-app` in Claude Code (github.com only, repo admin needed). Manual: install the Claude GitHub App, add secret, copy `examples/claude.yml`.
- Secrets: `ANTHROPIC_API_KEY` -> input `anthropic_api_key`; `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) -> input `claude_code_oauth_token`.
- No `prompt` input = interactive mode, responds to `trigger_phrase` (default `@claude`). With `prompt` = automation mode, output goes to the run log.
- Use `anthropics/claude-code-action@v1`. CLI flags go in `claude_args` (e.g. `--max-turns`, `--model`, `--allowedTools`).
- Workflow needs `id-token: write` for default GitHub App auth.
- Triggering user needs write access (`allowed_non_write_users` to widen); bots rejected unless in `allowed_bots`.
- Passing `github_token: ${{ secrets.GITHUB_TOKEN }}` stops CI firing on Claude's commits; omit it.
- Plain-text `prompt` has no shell or GitHub API access until granted via `--allowedTools` in `claude_args` or `permissions.allow` in `settings`.

Full flag table, JSON/stream event fields, all action inputs, sample workflows: [reference.md](reference.md).
