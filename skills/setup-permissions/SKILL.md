---
name: setup-permissions
description: Writes and debugs Claude Code permission rules (allow/ask/deny, path and Bash patterns), permission modes, autoMode config and the Bash sandbox. Use when the user says "allow this command", "stop asking me", "deny rule not working", "set up sandbox", "auto mode keeps blocking".
metadata:
  source: https://code.claude.com/docs/en/permissions.md
  verified: 2026-11-25
---

# Setup permissions

Rules live under `permissions.allow` / `ask` / `deny` in settings JSON. Format: `Tool` or `Tool(specifier)`. Full tables: [reference.md](reference.md).

## Precedence (most common surprise)

- Evaluated **deny, then ask, then allow**; first match wins; specificity doesn't matter. `Bash(aws *)` in deny blocks `Bash(aws s3 ls)` in allow. An ask rule prompts even if a narrower allow matches.
- Across scopes: denied at any level means no level can allow it. A user deny beats a project allow and vice versa. Managed settings can't be overridden, even by `--allowedTools`.
- Bare tool deny (`Bash`, `Bash(*)`, `"mcp__*"`) removes the tool from Claude's context. Scoped deny (`Bash(rm *)`) keeps the tool and blocks matching calls.
- PreToolUse hook `"allow"` doesn't bypass deny/ask rules. A hook exiting 2 blocks before rules are evaluated, even over an allow rule.
- Project `.claude/settings.json` `allow` rules and `additionalDirectories` apply only after workspace trust is accepted; `deny`/`ask` apply regardless. In `claude -p` they're not used in an untrusted folder.
- "Yes, and don't ask again" saves to `.claude/settings.local.json` at the git repo root (Bash commands, WebFetch domains). File-edit approvals last only until session end.
- CLAUDE.md instructions don't change permission rules.

## Bash rules

- `*` matches any text including spaces. Text before the first `*` is matched literally: put `*` after the subcommand. `Bash(git log *)` = only git log; `Bash(git * main)` also matches `git -c core.fsmonitor=... diff main`.
- `Bash(ls *)` matches `ls` and `ls -la` but not `lsof`; `Bash(ls*)` matches `lsof`. Trailing ` *` matches the bare command only when it's the only wildcard.
- `Bash(ls:*)` == `Bash(ls *)`. `:*` is recognized only at the end.
- Compound commands: separators `&&` `||` `;` `|` `|&` `&` newline. Every subcommand must be allowed. Deny/ask match any subcommand, including inside `$(...)`, subshells, `for` bodies.
- Stripped before matching (not configurable): `timeout`, `time`, `nice`, `nohup`, `stdbuf`, `command`, `builtin`, `noglob`, flagless `xargs`, and known-safe env assignments. `npx`, `docker exec`, `devbox run`, `mise exec`, `direnv exec` are NOT stripped: `Bash(devbox run *)` allows `devbox run rm -rf .`. Write one rule per inner command.
- Allow rules don't match past an unknown `FOO=bar` prefix; deny/ask do.
- Deny is not a security boundary: `Bash(curl *)` doesn't stop `/usr/bin/curl ...` or `sh -c 'curl ...'`; `Bash(git push *)` doesn't stop `git -C . push`. Use the sandbox or a PreToolUse hook.
- `Bash(watch *)` / `Bash(find *)` can't approve exec wrappers (`watch`, `setsid`, `ionice`, `flock`) or `find` with `-exec`/`-delete`/`-fprint`/`-files0-from`. Use an exact rule like `Bash(find build -type f -delete)`.
- Built-in read-only commands (`ls`, `cat`, `grep`, `find`, `wc`, `diff`, `cd`, read-only `git`, ...) run without prompt in every mode; not configurable, add `ask`/`deny` to force a prompt. Commands over 10,000 chars always prompt.
- Redirect targets (`>`, `>>`, `2>`, `tee`) are checked against `Edit` rules; `<` against `Read` rules. `Bash(git commit *)` allows the command, not the target.
- Startup warns about an allow rule with `*` before the subcommand.

## Read / Edit path patterns (gitignore syntax)

| Pattern | Anchors at |
| :- | :- |
| `//path` | filesystem root (`Edit(//tmp/scratch.txt)`) |
| `~/path` | home directory |
| `/path` | the settings source: project/local settings = primary working dir; user settings = `~/.claude/`; `--settings` file = that file's dir |
| `path` or `./path` | current directory |

- `/etc/hosts` in a rule is NOT absolute (anchors at settings source); use `//etc/hosts`. A `Read(/secrets/**)` in user settings blocks `~/.claude/secrets/**`. For user-wide rules use `//` or `~/`.
- Bare filenames match at any depth: `Read(.env)` == `Read(**/.env)` under cwd. `Read(//**/.env)` = anywhere.
- Single-segment dir like `src/**`: as allow, only `<cwd>/src`; as deny/ask, any depth. Use `**/src/**` for any depth everywhere.
- Rules on `Write(path)`, `Grep(path)`, `Glob(path)`, `NotebookEdit(path)` don't match anything: use `Edit(...)` for writes, `Read(...)` for searches.
- A `Read` deny also blocks Edit/Write on that path, but not NotebookEdit.
- Read/Edit deny doesn't stop scripts (Python/Node) or `grep -r .` that read files without naming them. For OS enforcement, sandbox plus strict mode.
- Negation: a deny/ask entry starting with ! carves out of earlier `path`/`./path` rules in the same file only, e.g. `Read(*.env)` then `Read(!sample.env)`. Can't reach `/`, `~/`, `//` rules or reopen a fully blocked directory.
- `.claudeignore` has no effect; move entries to `Read` deny rules.
- `Edit(*)`/`Write(*)` allow covers only working directories; bare `Edit` covers outside too.
- Symlinks: allow needs both link and target to match; deny applies if either matches.
- On Windows use `//c/**/.env`.

## Other rule forms

- WebFetch: `WebFetch(domain:example.com)` (exact host), `WebFetch(domain:*.example.com)` (subdomains, not apex). Bare `WebFetch` in deny removes the tool; `WebFetch(domain:*)` in deny keeps the tool, refuses fetches, and also blocks sandboxed hosts. Only `domain:` rules feed the sandbox allowlist.
- MCP: `mcp__server`, `mcp__server__*`, `mcp__server__tool`. No specifiers on MCP allow rules. Settings files skip any `mcp__` rule with parentheses. Allow globs need a literal `mcp__server__` prefix; `"*"` or `"mcp__*"` in allow is ignored. Server `my.server` becomes `mcp__my_server__*`.
- Agent: `Agent(Explore)`, `Agent(my-custom-agent)` in deny disables that subagent.
- Parameter match (deny/ask only): `Agent(model:opus)`, `Bash(run_in_background:true)`, `Bash(dangerouslyDisableSandbox:true)`. Can't target primary fields (`Bash(command:...)` is ignored with a warning).
- Use canonical tool names, not UI labels (`TaskStop`, not `Stop Task`).

## Permission modes

| Mode | Behavior |
| :- | :- |
| `default` (alias `manual`) | prompts for edits, shell, network |
| `acceptEdits` | edits + `mkdir`, `touch`, `rm`, `rmdir`, `mv`, `cp`, `sed` inside working dirs |
| `plan` | read/explore, no source edits until plan approved |
| `auto` | classifier reviews actions; no routine prompts |
| `dontAsk` | anything that would prompt is denied; allow rules still work |
| `bypassPermissions` | no prompts; allow rules have no effect; containers/VMs only |

- Set: `--permission-mode <mode>`, `permissions.defaultMode` in settings, `Shift+Tab` to cycle (dontAsk never in cycle; bypass only if enabled at launch).
- `defaultMode: "auto"` or `"bypassPermissions"` in `.claude/settings.json` or `.claude/settings.local.json` is ignored. Put it in `~/.claude/settings.json`.
- Deny rules block in every mode, including bypass. Ask rules, `AskUserQuestion`, and critical-path `rm`/`rmdir` are never auto-approved.
- `claude -p` with no mode starts in `default`; calls needing approval are denied. Use `--allowedTools` or `--permission-mode auto`.
- Lock out: `permissions.disableBypassPermissionsMode: "disable"`, `permissions.disableAutoMode: "disable"`.
- Protected paths (`.git`, `.claude`, `.vscode`, `.husky`, `.zshrc`, `.mcp.json`, ...): `permissions.allow` never pre-approves writes there; prompted in default/acceptEdits, classifier in auto, denied in dontAsk, allowed in bypass.
- Auto mode drops broad allow rules on entry: `Bash(*)`, `Bash(python*)`, `Bash(timeout *)`, `Bash(* --version)`, package-manager run commands, all `Agent` allow rules. Narrow ones like `Bash(npm test)` stay.

## Auto mode config (`autoMode`)

- Read only from `~/.claude/settings.json`, managed settings, `--settings`/SDK. **Ignored in `.claude/settings.json` and `.claude/settings.local.json`.**
- Fields: `environment`, `allow`, `soft_deny`, `hard_deny` (prose strings, not patterns), `classifyAllShell`. Put `"$defaults"` in every list you set or you lose built-ins.
- Inspect: `claude auto-mode defaults`, `claude auto-mode config`, `claude auto-mode critique`, `claude auto-mode reset`. Draft entries: `/auto-mode-setup`.
- Checkpoint pushes: `permissions.ask` with `Bash(git push *)`; ask rules run before the classifier.
- 3 blocks in a row or 20 total pauses auto mode (not configurable). Retry blocked actions via `/permissions` tab **Recently blocked**, press `r`.

## Sandbox (Bash, PowerShell, Monitor only)

- Off by default. Enable: `/sandbox` (saves to `.claude/settings.local.json`) or `"sandbox": {"enabled": true}`. macOS Seatbelt; Linux/WSL2 need `bubblewrap` and `socat`; native Windows runs unsandboxed.
- Doesn't cover Read/Edit/WebFetch tools, hooks, MCP servers. `denyRead` doesn't stop the Read tool.
- Defaults: writes to working dir + temp + added dirs; reads most of the machine (including `~/.ssh`); network via proxy with empty allowlist.
- Sandbox paths are normal: `/tmp/build` absolute, `~/.kube` home, `.` = settings source dir. Not the `//` convention of Read/Edit rules.
- Keys: `sandbox.autoAllowBashIfSandboxed`, `allowUnsandboxedCommands: false` (strict mode, no `dangerouslyDisableSandbox` retry), `failIfUnavailable`, `excludedCommands`, `filesystem.allowWrite/denyWrite/denyRead/allowRead`, `network.allowedDomains/deniedDomains`, `credentials`.
- Silent fallback: unsupported platform or missing deps runs commands unsandboxed unless `failIfUnavailable: true`.
- An allow rule matching a command also approves its unsandboxed retry.

`/permissions` lists every rule and which settings file it came from; edits apply from Claude's next tool call. Its **Auto mode** tab edits `autoMode` (saved to `~/.claude/settings.json`).

`/fewer-permission-prompts` scans recent transcripts for common read-only Bash and MCP calls and adds them to an allowlist in `.claude/settings.json` (per best-practices.md).
