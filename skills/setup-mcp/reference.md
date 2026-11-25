# MCP reference

Sources: https://code.claude.com/docs/en/mcp.md, https://code.claude.com/docs/en/mcp-quickstart.md

## Transports
| Type | How to add | Notes |
| - | - | - |
| `http` (alias `streamable-http`) | `claude mcp add --transport http [name] [url]` | Recommended. Falls back to SSE automatically (v2.1.265+) |
| `sse` | `claude mcp add --transport sse [name] [url]` | Deprecated |
| `stdio` | `claude mcp add [options] [name] -- [command] [args...]` | Entry with no `type` is read as stdio |
| `ws` | `claude mcp add-json` or `.mcp.json` only | Fields: `url`, `headers`, `headersHelper`, `timeout`, `alwaysLoad`. Header-only auth |
| `sdk` | SDK host apps only | Skipped in `.mcp.json` / `~/.claude.json` / settings |

## Converting another client's setup instructions
- URL `https://...` → `--transport http`; `wss://...` → `add-json` with `"type":"ws"`.
- Launch command → `claude mcp add example --env API_KEY=your-key -- npx -y @example/mcp-server`.
- `mcpServers` JSON block → `claude mcp add-json [key] '[inner object]'`. Add `type` to `url` entries; rename keys with characters outside letters, digits, `-`, `_`.

## Status values (`claude mcp list` / `get`)
| Status | Meaning |
| :- | :- |
| `✔ Connected` | Ready |
| `! Connected · tools fetch failed` | Connected, couldn't list tools; see `claude mcp get [name]` |
| `! Needs authentication` | Needs browser sign-in or a `--header` token |
| `✘ Failed to connect` | Server didn't respond; detail appended (v2.1.219+) |
| `✘ Connection error` | Attempt threw; no detail ever appended |
| `⏸ Pending approval (run claude to approve)` | Unapproved `.mcp.json` server |
| `✘ Rejected (see disabledMcpjsonServers in settings)` | Shown only in `claude mcp get` |
| `⊘ Disabled for this project (re-enable via /mcp)` | In project's `disabledMcpServers` |
| `✘ Blocked by enterprise managed policy` | Org policy; allow/denylist blocks are hidden instead |
| `not configured` | Remote entry with empty `url`; no connect attempt |
| `cached ... · connects on first use` | Tools from discovery cache (v2.1.221+); `MCP_DISCOVERY_CACHE=1` on / `0` off |

404 on HTTP shows `MCP endpoint not found at [origin]`; check the full path with `claude mcp get`.

## Project servers and trust
- Interactive sessions prompt before using `.mcp.json` servers. Reset: `claude mcp reset-project-choices`.
- `claude -p`, Agent SDK, and cloud sessions (outside a project's threads) load them without asking; so does `bypassPermissions` with `skipDangerousModePermissionPrompt` in user/managed settings.
- Keep one out: `disabledMcpjsonServers` (any mode), `--setting-sources` / SDK `settingSources`, or `--strict-mcp-config` (loads only `--mcp-config` servers).
- In an untrusted folder, approvals apply only from user `~/.claude/settings.json`, managed settings, `--settings`. Committed `enableAllProjectMcpServers` / `enabledMcpjsonServers` are ignored. Untracked `.claude/settings.local.json` applies only after trust.
- `disabledMcpServers` / `enabledMcpServers` (per project in `~/.claude.json`, written by `/mcp` toggle) are unrelated to `enabledMcpjsonServers` / `disabledMcpjsonServers`. `enabledMcpServers` is only for default-off built-ins like `computer-use`.

## Precedence details
1. Local, 2. Project, 3. User, 4. Plugin servers, 5. claude.ai connectors (in `-p`, SDK, VS Code connectors rank above plugins).
- Scopes match duplicates by name; plugins/connectors by endpoint. URLs differing only in scheme/host case, default port, or trailing slash are the same endpoint.
- `managedMcpServers` outranks all (v2.1.259+).
- Same name with different endpoints across scopes: warning; OAuth sign-ins are stored per endpoint.

## Env var expansion
- Fields: `command`, `args`, `env`, `url`, `headers`.
- Unset, no default: literal `${VAR}` kept, warning in `claude mcp list`.
- Credential names read as empty in remote `url`/`headers` (default ignored): `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `AWS_BEARER_TOKEN_BEDROCK`, `HTTPS_PROXY`, `NPM_TOKEN` and similar. `ANTHROPIC_BASE_URL` still expands. Debug: `claude --debug-file /tmp/claude-debug.log`, search `never expanded toward a remote server`.
- `claude mcp list` / `get` / `/mcp` show `${VAR}` by name, not value.

## OAuth
| Need | Command / field |
| - | - |
| Sign in | `/mcp` in session, or `claude mcp login [name]` (`--no-browser` forces URL prompt; over SSH use `ssh -t`) |
| Sign out / revoke | `claude mcp logout [name]`; `/mcp` → Clear authentication |
| Fixed callback port | `--callback-port 8080` or `"oauth":{"callbackPort":8080}` → `http://localhost:PORT/callback` |
| Pre-registered client | `--client-id ID --client-secret` (masked prompt) or `"oauth":{"clientId":"..."}` plus `--client-secret` flag |
| CI secret | `MCP_CLIENT_SECRET=... claude mcp add ... --client-secret` |
| Override discovery | `"oauth":{"authServerMetadataUrl":"https://..."}` (must be https) |
| Pin scopes | `"oauth":{"scopes":"channels:read chat:write"}` (space-separated; beats discovered scopes) |

- Client secret stored in keychain (macOS) or a credentials file; set only at add time. To change: `claude mcp remove`, re-add with `--client-secret` and same `--scope`. Flags only apply to HTTP/SSE.
- Default discovery: `/.well-known/oauth-protected-resource`, then `/.well-known/oauth-authorization-server`.
- Callback redirect fails after login: paste the full callback URL into the prompt in Claude Code.
- 403 `insufficient_scope`: add the scope to `oauth.scopes`, re-authenticate in `/mcp`.
- OAuth behind a header-checking proxy/gateway (v2.1.299+): put the proxy header in `headers`/`headersHelper`, keep `Authorization` out, sign in with `claude mcp login`.

## headersHelper
- Command prints a JSON object of string pairs to stdout; runs in a shell; 10 s limit; runs fresh on every connect, no caching; overrides same-named static `headers`.
- Env given to helper: `CLAUDE_CODE_MCP_SERVER_NAME`, `CLAUDE_CODE_MCP_SERVER_URL`, `CLAUDE_PLUGIN_ROOT` (plugins only).
- On a tool-call 401/403, re-runs helper and retries once.
- Working dir: plugin root (plugin); declaring project dir (`.mcp.json`, local scope); session primary dir (`--mcp-config`, SDK, project agent file); `~/.claude` or `CLAUDE_CONFIG_DIR` (user scope, managed, connectors). Use absolute paths.
- Helpers from project `.mcp.json` or plugins run without credential-looking env vars (names containing `TOKEN`, `SECRET`, `PASSWORD`, `KEY`, `AUTH`); read secrets from a file.
- Project/local helpers run only after accepting the trust dialog for that folder (parent trust doesn't count). Until then static `headers` only. Non-dialog trust: `projects["[path]"].hasTrustDialogAccepted: true` in `~/.claude.json`.

## Timeouts and limits
| Setting | Default / effect |
| - | - |
| `MCP_TIMEOUT` (ms) | Server startup timeout, default 30 s |
| `MCP_TOOL_TIMEOUT` | Tool-call wall clock; default about 28 hours when unset |
| per-server `"timeout"` (ms) | Overrides `MCP_TOOL_TIMEOUT` for that server; values under 1000 ignored |
| HTTP/SSE per-request timer | Max of 60 s, the tool timeout, and `MCP_TIMEOUT` |
| `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT` (ms) | Idle abort; default 5 min remote, 30 min stdio; `0` disables |
| `CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS` | Main-conversation calls move to background after 2 min; `0` disables |
| `MAX_MCP_OUTPUT_TOKENS` | Default 25,000; warning at fixed 10,000 |
| Text result over 50,000 chars | Saved to file in session `tool-results` dir (not changed by `MAX_MCP_OUTPUT_TOKENS`) |
| `_meta["anthropic/maxResultSizeChars"]` | Per-tool raise, ceiling 500,000 chars |
| HTTP/SSE response, WS message | 16 MiB max |
| Error text | Over about 11,000 chars keeps first and last 5,000 |
| Tool full name | Over 128 chars is dropped from what Claude sees |
| `MCP_CONNECTION_NONBLOCKING=0` | Startup waits for all servers (default: background connect) |

- Remote drop mid-session: 5 reconnect attempts, backoff from 1 s doubling. First connection: up to 3 retries on transient errors (not stdio, not ws, not auth/404).
- stdio stop on macOS/Linux: `SIGINT`, `SIGTERM` after 100 ms, `SIGKILL` after a further 400 ms.

## Tool search
| `ENABLE_TOOL_SEARCH` | Behavior |
| :- | :- |
| unset / `true` | All MCP tools deferred, loaded on demand |
| `auto` | Load upfront while under 10% of context; search above that |
| `auto:N` | Custom threshold, N 0-100 |
| `false` | All loaded upfront |

- Also settable in settings.json `env`. `permissions.deny: ["ToolSearch"]` also loads tools upfront.
- `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` keeps tool search off; `ENABLE_TOOL_SEARCH` can't override it.
- Not used on models before Opus 4 / Sonnet 4 (Agent Platform: before 4.5 models) or Microsoft Foundry on Azure.
- Server-level `"alwaysLoad": true` loads that server's tools upfront and makes startup wait (5 s connect cap). `"alwaysLoad": false` defers all its tools, even ones the author marked (v2.1.287+).
- Description limits: 4,096 chars (server instructions, upfront tools), 16,384 (deferred tools); change both with `CLAUDE_CODE_MAX_MCP_DESCRIPTION_LENGTH` (v2.1.280+).
- Without tool search, Claude isn't told about failed server connections.

## claude.ai connectors
- Turn off: `"disableClaudeAiConnectors": true` in any settings scope (any-source-true), or `ENABLE_CLAUDEAI_MCP_SERVERS=false claude`. `--mcp-config` servers unaffected.
- Per connector: `/mcp` toggle per project, or `deniedMcpServers` entry like `"claude.ai Slack"`.

## Tool naming
- Tool full name: `mcp__[server]__[tool]`. Plugin servers: `mcp__plugin_[plugin]_[server]__[tool]`; a matcher using the bare server key never fires for them.
- MCP prompts: `/servername:promptname (MCP)` or `/mcp__servername__promptname args`.

## Troubleshooting extras
- `/mcp` shows no servers: added from another project (local scope), wrong file path, or malformed entry.
- Remove when the name exists in multiple scopes: pass `--scope`.
- Resumed session: a tool call waits up to 10 s for a still-connecting server, else `No such tool available`.
