---
name: setup-mcp
description: Adds, configures and debugs MCP servers in Claude Code: claude mcp add, scopes, .mcp.json, OAuth, tool search, timeouts. Use when the user says "add an MCP server", "connect Notion/GitHub to Claude", "set up .mcp.json", "MCP server won't connect", "Needs authentication", or MCP tools are missing.
metadata:
  source: https://code.claude.com/docs/en/mcp.md
  verified: 2026-11-25
---

# Set up MCP servers

Request: $ARGUMENTS

## Footguns first
- Run `claude mcp ...` in a shell, not inside a `claude` session. Inside a session use `/mcp`.
- stdio: everything after `--` goes to the server untouched. Without `--`, server flags like `--port` or `-y` get parsed as Claude's own options.
- `--env KEY=value` takes multiple pairs: if the server name comes right after `--env`, the CLI reads it as another pair and rejects it. Put another option (e.g. `--transport stdio`) between them, or put `--env` after the name.
- JSON entry with `url` but no `type` = config error (no `type` is read as stdio). Add `"type": "http"` (or `"sse"` / `"ws"`). `streamable-http` is accepted as an alias for `http`.
- `--transport` doesn't accept `ws`. WebSocket only via `claude mcp add-json` or `.mcp.json` with `"type":"ws"`; header-only auth, no OAuth.
- SSE is deprecated. `--transport http` auto-falls back to SSE (v2.1.265+).
- Server names via `claude mcp`: letters, numbers, hyphens, underscores only. Reserved (skipped/rejected): `workspace`, `claude-in-chrome`, `computer-use`, `Claude Preview`, `Claude Browser`.
- Default scope is `local`: tied to the project dir where you ran the command. "No MCP servers" in another project = re-add there or use `--scope user`.
- Scope is fixed at add time. To change: `claude mcp remove [name] --scope local`, then re-add with the new `--scope`.
- Same name in several scopes: highest-precedence entry wins whole; fields are NOT merged.
- `.mcp.json` is read at session start: restart after editing. Malformed entries are skipped; `claude mcp list` shows the parse warning.
- Configured `Authorization` header (static or `headersHelper`) disables OAuth fallback for that server; a 401/403 shows as failed, not "needs auth".
- In a remote server's `url`/`headers`, credential vars like `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `AWS_BEARER_TOKEN_BEDROCK`, `NPM_TOKEN` expand to empty (default ignored). Copy into your own var name.
- Empty-string var counts as set: `${VAR:-default}` gives empty, not the default.
- Hidden whitespace (pasted token with trailing newline) is not trimmed; `claude mcp list` / `/mcp` warn about it.

## Add a server
```bash
# Remote HTTP (recommended)
claude mcp add --transport http notion https://mcp.notion.com/mcp
claude mcp add --transport http secure-api https://api.example.com/mcp \
  --header "Authorization: Bearer your-token"

# Local stdio: options, name, then -- command
claude mcp add --env AIRTABLE_API_KEY=YOUR_KEY --transport stdio airtable \
  -- npx -y airtable-mcp-server

# From JSON (pass the object INSIDE mcpServers, not the wrapper)
claude mcp add-json weather-api '{"type":"http","url":"https://api.weather.com/mcp","headers":{"Authorization":"Bearer token"}}'
cat server.json | claude mcp add-json [name] -     # v2.1.327+, outside a session

# Import from Claude Desktop (macOS and WSL only; interactive picker)
claude mcp add-from-claude-desktop
```
- Short flags: `-s`/`--scope`, `-e`/`--env`, `-t`/`--transport`, `-H`/`--header`.
- Success prints `Added ...`; verify with `claude mcp get [name]`.

## Scopes
| Scope | Stored in | Loads in |
| - | - | - |
| `local` (default) | `~/.claude.json` under `projects["/path"].mcpServers` | this project, only you |
| `project` | `.mcp.json` at project root (commit it) | everyone who clones |
| `user` | `~/.claude.json` top-level `mcpServers` | all your projects |

Precedence: local, project, user, plugin servers, claude.ai connectors. Not read: `~/.claude/.mcp.json`, `~/.claude/mcp.json`, `~/.claude/config/mcp.json`.

## .mcp.json
```json
{
  "mcpServers": {
    "api-server": {
      "type": "http",
      "url": "${API_BASE_URL:-https://api.example.com}/mcp",
      "headers": { "Authorization": "Bearer ${API_KEY}" }
    },
    "playwright": { "type": "stdio", "command": "npx", "args": ["-y", "@playwright/mcp@latest"] }
  }
}
```
- `${VAR}` / `${VAR:-default}` work in `command`, `args`, `env`, `url`, `headers`. Unset with no default: loads with literal `${VAR}` and warns.
- Project servers need approval in interactive sessions. Re-prompt: `claude mcp reset-project-choices`. `-p`, SDK and cloud sessions load them without asking; block with `disabledMcpjsonServers` or `--strict-mcp-config`.
- Approvals committed in `.claude/settings.json` (`enableAllProjectMcpServers`, `enabledMcpjsonServers`) are ignored until the workspace is trusted.
- stdio servers get `CLAUDE_PROJECT_DIR` in their env; to use it in `command`/`args` write `${CLAUDE_PROJECT_DIR:-.}`.

## Manage
```bash
claude mcp list                  # health status per server
claude mcp get [name]            # scope, command/URL, Issue: line on failure
claude mcp remove [name] [--scope local|project|user]
claude mcp login [name] [--no-browser]   # OAuth from shell; logout [name] to clear
```
- In session: `/mcp` (status, authenticate, reconnect, toggle). `/mcp reconnect all` retries failed servers (v2.1.284+).
- `remove` deletes stored OAuth tokens but does not revoke them; run `claude mcp logout [name]` first to revoke.
- Disable without removing: toggle off in `/mcp` (saved per project in `~/.claude.json` `disabledMcpServers`).
- Block a tool or whole server: permission `deny` rule naming `mcp__[server]__[tool]` or `mcp__[server]`.

## Auth
- OAuth: add the server, then `/mcp` and follow the browser flow (or `claude mcp login [name]`). `-p` and SDK runs can't do OAuth: sign in interactively first.
- No dynamic client registration ("Incompatible auth server"): `claude mcp add --transport http --client-id ID --client-secret --callback-port 8080 my-server URL` (secret prompted masked; `MCP_CLIENT_SECRET` env for CI). Secret can only be set at add time.
- Fixed redirect URI: `--callback-port PORT` matches `http://localhost:PORT/callback`.
- Short-lived tokens/SSO: `"headersHelper": "command"` printing a JSON object of headers; 10 s limit; project/local helpers run only after the folder trust dialog.

## Tool search, limits, timeouts
- Tool search is on by default: only tool names + server instructions load; tools are found on demand. `ENABLE_TOOL_SEARCH=false` loads all upfront; `auto` / `auto:N` = threshold mode (default 10% of context).
- Keep one server always loaded: `"alwaysLoad": true` in its entry. `"alwaysLoad": false` defers all its tools.
- `MCP_TIMEOUT` (ms): startup timeout, default 30 s. `MCP_TOOL_TIMEOUT` or per-server `"timeout"` (ms, >= 1000) for tool calls.
- `MAX_MCP_OUTPUT_TOKENS`: default 25,000; warning at 10,000. Text results over 50,000 chars are saved to a file regardless.

## Troubleshoot
- `✘ Failed to connect`: read the detail in `claude mcp list` / `Issue:` in `claude mcp get`. HTTP: `curl -I URL` (404/405 = up, 401/403 = needs auth). stdio: run the command yourself; compare with `claude mcp get` (missing `--`?).
- Startup timeout: `MCP_TIMEOUT=60000 claude`.
- Connected but no tools: usually a missing required env var; add `--env` or `env`.
- `already exists`: same name at same scope; remove first or rename.

Full tables (status meanings, OAuth fields, timeouts, tool search values, headersHelper rules): [reference.md](reference.md)
