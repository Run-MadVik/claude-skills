# run-headless reference

Sources (verified 2026-11-25):
- https://code.claude.com/docs/en/headless.md
- https://code.claude.com/docs/en/cli-reference.md
- https://code.claude.com/docs/en/github-actions.md
- https://code.claude.com/docs/en/best-practices.md (batch loop)

## Print-mode flags

| Flag | Behavior |
| - | - |
| `--print`, `-p` | Non-interactive. Rejects `--bg`; rejects `--cloud` with a task description |
| `--output-format` | `text` (default), `json`, `stream-json` |
| `--input-format` | `text`, `stream-json` |
| `--json-schema` | Validated JSON output after the agent finishes, in `structured_output`. Print mode only. Invalid schema exits with `Error: --json-schema is not a valid JSON Schema`. `format` keyword accepted but not enforced |
| `--include-partial-messages` | Partial streaming events. Requires `--print` and `--output-format stream-json` |
| `--verbose` | Full turn-by-turn output; used with `stream-json` in the docs' examples |
| `--forward-subagent-text` | Emit subagent text/thinking blocks. Requires `--print` and `--output-format stream-json` |
| `--include-hook-events` | Hook lifecycle events in the stream. Requires `--output-format stream-json` |
| `--replay-user-messages` | Re-emit stdin user messages on stdout. Requires `--input-format stream-json` and `--output-format stream-json` |
| `--max-turns` | Limit agentic turns. Print mode only. No limit by default. With `--input-format stream-json`, a still-queued message starts a new turn with its own limit |
| `--max-budget-usd` | Stop once estimated spend reaches the amount. Print mode only. Subagent spend counts; spend restored from earlier runs via `--continue`/`--resume` doesn't. Can be overshot. At the cap, spawning a subagent fails with `Budget limit reached` and background subagents stop (v2.1.217+) |
| `--no-session-persistence` | Sessions not saved, cannot be resumed. Print mode only |
| `--continue`, `-c` | Most recent conversation in the current directory. Plain `--continue` skips `-p`/SDK/`/loop` sessions; `claude -p --continue` includes them |
| `--resume`, `-r` | By session ID, name, or absolute path to a `.jsonl` transcript. ID search covers every project on the machine (v2.1.223+) |
| `--fork-session` | With `--resume`/`--continue`, create a new session ID |
| `--session-id` | Use a specific session ID (must be a valid UUID) |
| `--bare` | Skip discovery of hooks, skills, commands, subagents, plugins, MCP servers, auto memory, CLAUDE.md. Sets `CLAUDE_CODE_SIMPLE` |
| `--fallback-model` | Comma-separated fallback chain, e.g. `sonnet,haiku` |
| `--model` | Alias (`sonnet`, `opus`, `haiku`, `fable`) or full model name |
| `--mcp-config` | MCP servers from JSON files/strings. With `-p`, waits for pending servers up to `MCP_TIMEOUT` (30s default) |
| `--strict-mcp-config` | Ignore `.mcp.json`, `~/.claude.json`, plugin servers; load only `--mcp-config` |
| `--settings` | Settings file or inline JSON; file must be a regular file of at most 2 MiB |

## Tool and permission flags

| Flag | Behavior |
| - | - |
| `--allowedTools`, `--allowed-tools` | Tools that run without prompting. Permission rule syntax, e.g. `"Bash(git log *)" "Bash(git diff *)" "Read"` or `"Read,Edit,Bash"` |
| `--disallowedTools`, `--disallowed-tools` | Deny rules. Bare name removes the tool (`"Edit"`, `"*"` = all, `"mcp__*"` = all MCP). Scoped rule (`Bash(rm *)`) keeps tool, denies matching calls |
| `--tools` | Restrict built-in tools: `""` none, `"default"`, or `"Bash,Edit,Read"`. Doesn't affect MCP tools. On macOS/Linux/WSL the default set omits `Glob` and `Grep` |
| `--permission-mode` | `default` (alias `manual`, v2.1.200+), `acceptEdits`, `plan`, `auto`, `dontAsk`, `bypassPermissions`. Overrides `defaultMode` |
| `--dangerously-skip-permissions` | Same as `--permission-mode bypassPermissions` |
| `--permission-prompt-tool` | MCP tool (`mcp__<server>__<tool>`) that answers permission prompts |
| `--permission-prompts` | `host` (default) or `none` (deny anything that would prompt). v2.1.259+. Persistent equivalent: `permissions.denyInsteadOfPrompting: true` |

Mode notes for `-p`:
- `auto`: a classifier reviews most actions. A bare `Bash` in `--allowedTools` is dropped in a run that starts in auto mode.
- `dontAsk`: denies every call that would prompt. Still runs read-only commands, working-dir reads, and anything matching `--allowedTools`/`permissions.allow`.
- `acceptEdits`: writes files and auto-approves `mkdir`, `touch`, `mv`, `cp`; other shell commands and network requests still need an allow rule.
- With `--permission-prompts none`, `AskUserQuestion` is removed and unanswered MCP elicitations are cancelled.

## System prompt flags

| Flag | Behavior |
| - | - |
| `--system-prompt` | Replace the entire default prompt |
| `--system-prompt-file` | Replace with file contents |
| `--append-system-prompt` | Append to the default prompt |
| `--append-system-prompt-file` | Append file contents |
| `--system-prompt-snapshot` | `on` (default) reuses the prompt recorded on the first request; `off` rebuilds every request (v2.1.257+) |
| `--append-subagent-system-prompt[-file]` | Append to every subagent's system prompt |

- Append and replace can be combined. Appended file content comes before `--append-system-prompt` text regardless of flag order.
- A line containing only `__SYSTEM_PROMPT_DYNAMIC_BOUNDARY__` in replacement text splits cached static part from per-run part (v2.1.275+).
- In bare mode, recording is off unless `--system-prompt-snapshot on`.

## Bare mode loading

Load what bare mode skips with flags: `--append-system-prompt[-file]`, `--settings`, `--mcp-config`, `--agents`, `--plugin-dir`/`--plugin-url`. Settings files and their permission rules are still read. `--add-dir` folders: `.claude/skills/` loads, `.claude/commands/` and `.claude/agents/` don't. In bare mode: no system reminders, no background commands or background subagents. The docs say `--bare` will become the default for `-p` in a future release.

## Output fields

`json` output:
- `result`: text result
- `session_id`
- `total_cost_usd` plus a per-model cost breakdown (client-side estimates)
- `structured_output`: only with `--json-schema`, absent if the run ended without valid output

`stream-json` events:
- Find each `result` message by `type`; a task notification can follow a result and start another turn.
- Text deltas: `select(.type == "stream_event" and .event.delta.type? == "text_delta") | .event.delta.text`
- `parent_tool_use_id`: `null` for the main conversation; the Agent/Skill `tool_use` ID for subagents; starts with `forked-command-` for a `/skill` passed as the prompt.
- `system/init`: first event (after any `plugin_install` / SessionStart/Setup hook events). Fields: `plugins`, `plugin_errors`, `mcp_servers` (`name`, `status`), `mcp_server_errors` (`name`, `type`, `message`; key omitted when none), optional `capabilities`.
- `system/api_retry`: `attempt`, `max_retries`, `retry_delay_ms`, `error_status`, `error` (e.g. `rate_limit`, `overloaded`, `authentication_failed`), `session_id`.
- `permission_denied` system messages; the final result lists them in `permission_denials` (with `--permission-prompts none`).

## Slash commands in `-p`

- `/skill-name` in the prompt string is expanded. Skills from MCP servers aren't supported.
- Terminal-only commands such as `/login` aren't available.
- `/model sonnet`, `/effort`, `/config key=value` take values as arguments.

## GitHub Actions

Setup:
- `/install-github-app` needs the `gh` CLI signed in, github.com remotes only, repo admin. Saves secret as `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`, opens a PR with `claude.yml` (and `claude-code-review.yml` if selected).
- App permissions the action uses: Contents, Issues, Pull requests (read and write).
- Org rollout: shared secret should be an API key, not an OAuth token (tied to whoever ran `claude setup-token`).
- OIDC instead of a secret: `anthropic_federation_rule_id`, `anthropic_organization_id`, optional `anthropic_service_account_id`, `anthropic_workspace_id`; needs `id-token: write`.

Action inputs (`with:`):

| Input | Notes |
| - | - |
| `prompt` | Plain text or `/skill-name`. Omitted = interactive (trigger phrase) mode |
| `claude_args` | Any CLI arguments |
| `anthropic_api_key` | Claude API key |
| `claude_code_oauth_token` | Subscription token from `claude setup-token` |
| `github_token` | Omit to authenticate as the Claude GitHub App |
| `plugin_marketplaces` | Newline-separated marketplace Git URLs |
| `plugins` | Newline-separated `plugin-name@marketplace-name` |
| `settings` | JSON string or path to settings file |
| `trigger_phrase` | Default `@claude` |
| `allowed_non_write_users` | Allow users without write access (needs your own `github_token`) |
| `allowed_bots` | Bots allowed to trigger (including the scheduled-run actor if it is a bot) |
| `use_bedrock` / `use_vertex` / `use_foundry` | `"true"` to route through that cloud provider |

Gotchas:
- `@claude` must be a complete word, not `/claude` or `@claude-bot`.
- Repo skills need `actions/checkout` before the action step.
- The inline-comment MCP server starts only when `--allowedTools` in `claude_args` names `mcp__github_inline_comment__create_inline_comment`, even if the skill's `allowed-tools` lists it.
- Fork PRs on public repos get no secrets.
- Scheduled workflows run only from the default branch; public repos disable them after 60 days without activity.
- Upgrading from `@beta`: use `@v1`, drop `mode`, `direct_prompt` -> `prompt`, `max_turns`/`model` -> `claude_args`, `custom_instructions` -> `--append-system-prompt`.

Mention workflow (interactive mode):

```yaml
name: Claude Code
on:
  issue_comment:
    types: [created]
  pull_request_review_comment:
    types: [created]
jobs:
  claude:
    if: contains(github.event.comment.body, '@claude')
    runs-on: ubuntu-latest
    permissions:
      contents: write
      pull-requests: write
      issues: write
      id-token: write
      actions: read
    steps:
      - uses: actions/checkout@v6
        with:
          fetch-depth: 1
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
```

Scheduled workflow (automation mode):

```yaml
name: Daily Report
on:
  schedule:
    - cron: "0 9 * * *"
jobs:
  report:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      issues: read
      id-token: write
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          prompt: "Generate a summary of yesterday's commits and open issues"
          claude_args: |
            --model claude-opus-5-5
            --allowedTools "mcp__github__list_commits,mcp__github__list_issues"
```
