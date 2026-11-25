# Permissions reference

Sources (verified 2026-11-25):
- https://code.claude.com/docs/en/permissions.md
- https://code.claude.com/docs/en/permission-modes.md
- https://code.claude.com/docs/en/auto-mode-config.md
- https://code.claude.com/docs/en/sandboxing.md
- https://code.claude.com/docs/en/best-practices.md (/fewer-permission-prompts)

## Bash wildcard examples

| Rule | Matches | Doesn't match |
| :- | :- | :- |
| `Bash(npm run build)` | `npm run build` | `npm run build --watch` |
| `Bash(npm run *)` | `npm run build`, `npm run test --watch`, `npm run` | `npm install` |
| `Bash(git log * main)` | `git log --oneline main`, `git log -5 main` | `git log main`, `git push origin main` |
| `Bash(git * main)` | `git merge main`, `git push origin main`, `git -c core.fsmonitor=<script> diff main` | `git log` |
| `Bash(* --version)` | `node --version`, `bash -c 'echo hi' --version` | `node -v` |
| `Bash(ls *)` | `ls -la`, `ls` | `lsof` |
| `Bash(ls*)` | `ls -la`, `lsof` | |
| `Bash(* --help *)` | `npm --help x` | `npm --help` |

- `Bash(git:* push)`: colon is literal mid-pattern, won't match git commands.
- `&&`/`||` with nothing after (`npm test &&`) is unparseable: no allow rule approves it.
- "Don't ask again" on a compound command saves one rule per subcommand needing approval, up to 5.
- PowerShell rules use the same shape; bare `PowerShell` / `PowerShell(*)` match every command.

### What a deny/ask Bash rule doesn't stop

| Rule | Stops | Doesn't stop |
| :- | :- | :- |
| `Bash(curl *)` | `curl https://example.com` | `/usr/bin/curl ...`, `sh -c 'curl ...'` |
| `Bash(rm *)` | `rm -rf build/` | `/bin/rm -rf build/`, `bash -c 'rm -rf build/'` |
| `Bash(git push *)` | `git push origin main` | `git -C . push origin main`, `git -c push.default=current push origin main` |

Restricting curl by URL (`Bash(curl http://github.com/ *)`) misses options before the URL, `https`, redirects, and `$URL` variables. Docs suggest denying `curl`/`wget` and allowing `WebFetch(domain:github.com)`, paired with the sandbox network allowlist.

### Read-only commands that still prompt in Manual mode

- Unquoted globs with write/exec-capable commands (`find`, `sort`, `sed`, `git`); `ls *.ts` is fine.
- `docker` with `-H`, `--context`, Podman `--url`/`--connection`.
- `file -m/--magic-file`, `-f/--files-from`.
- `ps` with an `e` option (`ps auxe`, `ps aux -e`); `ps aux`, `ps -ef` fine.
- `which -i/--read-alias/--read-functions`.
- UNC paths on Windows.
- Writes to special shell variables like `PATH`, `IFS`.
- Unparseable commands; over 10,000 characters.
- `cd` into another directory combined with `git` (repo hooks could run).
- `cd` with a redirect whose target can't be resolved (`2>/dev/null` is fine).

### Redirect checks

- Output (`>`, `>>`, `2>`, `tee`): `Edit` allow/deny rules, protected paths, working dirs. Target starting with `~` or containing a glob needs approval. `Bash(tee *)` doesn't cover destinations outside working dirs.
- Input (`<`): `Read` rules and working dirs (v2.1.257+). Globs or a relative path after a `cd` always need approval.
- Not checked: `/dev/null`, `2>&1`, `<&3`, here-docs, here-strings.

## Path pattern depth

| Rule | Matches `src/app.ts` | Matches `vendor/pkg/src/lib.js` |
| :- | :- | :- |
| `Edit(src/**)` as allow | Yes | No |
| `Edit(src/**)` as deny/ask | Yes | Yes |
| `Edit(/src/**)` any type | Yes | No |
| `Edit(**/src/**)` any type | Yes | Yes |

`/path` anchor by settings source:

| Rule defined in | `/path` resolves to |
| :- | :- |
| `.claude/settings.json` | primary working directory |
| `.claude/settings.local.json` | primary working directory (not repo root; in a worktree, that worktree) |
| `~/.claude/settings.json` | `~/.claude/path` |
| `--settings <file>` | directory of that file |
| CLI flags / session rules | primary working directory |

- In gitignore patterns `*` matches one segment, `**` crosses directories.
- Rules you write aren't escaped; "don't ask again" escapes `[`, `]`, `*`. `Edit(./Finance (2024)/**)` works as spelled.
- On macOS/Linux, a `//`, `~/`, or `/` deny/ask rule through a symlinked dir also applies at the real location (`Read(//etc/**)` blocks `/private/etc/hosts`), v2.1.268+.
- A `Read` deny also applies to `@file` mentions, pasted image paths, @-mentioned directory listings (v2.1.290+), and IDE-shared selections (best effort).
- Network paths (UNC, `/net/...`): allow rules, hook `"allow"`, and auto mode don't skip the prompt (v2.1.292+); `dontAsk` denies.

## WebFetch: bare vs `domain:*`

| Rule | In `allow` | In `deny` |
| :- | :- | :- |
| `WebFetch` | fetch without prompt; sandbox hosts unchanged | tool removed; sandbox hosts unchanged |
| `WebFetch(domain:*)` | fetch without prompt; sandboxed commands can reach any host | tool kept, every fetch refused; sandboxed commands reach no host |

- Matching is case-insensitive; trailing `.` stripped. Non-leading `*` matches one label only: `example.*` matches `example.org`, not `example.evil.com`. Wildcards need v2.1.172+.
- The sandbox honors only leading `*.` and bare `*` forms.

## MCP edge cases

- Plugin server: `mcp__plugin_<plugin>_<server>__*`.
- Server name containing `__` or ending in `_` (e.g. `reports__v2`): allow with `mcp__reports__v2__*`. As deny/ask, `mcp__reports` also covers `reports__v2`.
- To match an MCP tool parameter, use `--disallowedTools`; settings files skip `mcp__` rules with parentheses.
- Org connector tools set to `ask` prompt even in auto and bypass; allow rules don't apply.
- Claude.ai connectors: `mcp__claude_ai_<server>__<tool>`.

## Parameter rules (deny/ask only)

- One parameter per rule; top-level scalar fields only; value supports `*`; omitted parameter never matches; compared to literal input (`Agent(model:opus)` doesn't match a full model ID); whitespace around `:` ignored.
- Not matchable: `command` (Bash/PowerShell), `file_path` (Read/Edit/Write), `path` (Grep/Glob), `notebook_path`, `url`.
- Find parameter names: `claude -p "..." --output-format stream-json --verbose`, look at the `tool_use` block's `input`.

## Cd rules (`/cd` command only)

- Bare `Cd` deny disables `/cd`. Any `Cd` allow rule switches `/cd` to allowlist mode.
- Anchored to the whole directory path, not gitignore: `*` = one segment, `**` = across segments, trailing `/**` includes the root.

| Rule | Matches | Doesn't match |
| - | - | - |
| `Cd(~/code/*)` | `~/code/app` | `~/code/app/src`, `~/code` |
| `Cd(~/code/**)` | `~/code` and below | outside `~/code` |
| `Cd(**/node_modules)` | any `node_modules` under cwd | `node_modules/pkg` |

## Related permission keys

- `permissions.additionalDirectories` (also `--add-dir`, `/add-dir`): file access only; settings-listed dirs load no config.
- `permissions.blockReadsOutsideWorkingDirectories`, `permissions.blockWritesOutsideWorkingDirectories` (v2.1.314+): refuse file-tool access outside working dirs in every mode, including bypass. Write block doesn't limit shell, MCP, or hooks.
- `permissions.denyInsteadOfPrompting: true` (user or managed settings): deny calls that would wait on a prompt, in the current mode.
- `allowManagedPermissionRulesOnly` (managed): managed settings become the only rule source.
- `disableBypassPermissionsMode` works from any scope, not only managed.
- A tracked-in-git `.claude/settings.local.json` (or symlinked `.claude`) is treated as repo-supplied and needs trust.

## Permission modes detail

Starting mode, first that applies:
1. `--permission-mode` or `--dangerously-skip-permissions`
2. `permissions.defaultMode` (settings precedence; project/managed outrank user). `auto` and `bypassPermissions` are ignored from `.claude/settings.json` / `.claude/settings.local.json`.
3. Built-in: `default` if any settings file sets `disableAutoMode: "disable"`, or for `claude -p`/SDK; otherwise `auto` in terminal/VS Code on v2.1.283+.

Status bar labels: `⏸ manual mode on`, `⏵⏵ accept edits on`, `⏸ plan mode on`, `⏵⏵ auto mode on`, `⏵⏵ don't ask on`, `⏵⏵ bypass permissions on`.

`Shift+Tab` cycle: from `auto` goes to `default`, then `default` → `acceptEdits` → `plan`, then optional modes (`bypassPermissions` first, `auto` last). `--allow-dangerously-skip-permissions` adds bypass to the cycle without activating it.

- VS Code: `claudeCode.initialPermissionMode` (no `auto`); the extension never reads project settings for the starting mode.
- Cloud sessions ignore `defaultMode` `dontAsk` and `bypassPermissions` from settings, silently.
- `acceptEdits`: `touch` with options, globs, or prefixes still prompts; other Bash outside the read-only set prompts.
- Plan mode: `useAutoModeDuringPlan` (default on) sends shell commands to the classifier when auto mode is available. Leave with `Esc` at the approval prompt; `Shift+Tab` there approves the plan. `/plan` prefix enters for one prompt. `Ctrl+G` edits the plan.
- `dontAsk` denies: your `ask` rules, `AskUserQuestion`, org-`ask` connector tools, `requiresUserInteraction` MCP tools.
- `bypassPermissions`: refused as root/sudo on Linux/macOS (outside a recognized sandbox); refused with `--restricted`. First interactive accept writes `skipDangerousModePermissionPrompt: true` to `~/.claude/settings.json`. Cannot be entered mid-session unless enabled at launch.
- Auto mode models: Opus 4.6+, Sonnet 4.6+, Haiku 5.5, Fable on Anthropic API; Bedrock/Agent Platform/Foundry need Sonnet 5+, Opus 4.7+, Haiku 5.5, Fable. Sonnet 4.5, Opus 4.5, Haiku 4.5 unsupported.

### Protected paths

Mode outcome: `default`/`acceptEdits` prompt, `auto` classifier, `dontAsk` deny, `bypassPermissions` allow, `plan` classifier when available else prompt.

- Directories: `.git`, `.config/git`, `.vscode`, `.idea`, `.husky`, `.cargo`, `.devcontainer`, `.yarn`, `.mvn`, `.claude` (except `.claude/worktrees/`, own plan files, auto-memory and agent-memory markdown), `--plugin-dir` dirs, `~/.claude/dev-mods/`.
- Files: `.gitconfig`, `.gitmodules`, shell rc/profile files (`.bashrc`, `.zshrc`, `.zprofile`, `.profile`, `.envrc`, ...), `.npmrc`, `.yarnrc`, `.yarnrc.yml`, `bunfig.toml`, `.bazelrc`, `.pre-commit-config.yaml`, `lefthook.yml`, wrapper properties, `.devcontainer.json`, `.ripgreprc`, `pyrightconfig.json`, `.mcp.json`, `.claude.json`, files passed via `--settings`/`--mcp-config`/`--agents`.
- `Edit(.claude/**)` in allow doesn't change this; the prompt offers a session-scoped "allow Claude to edit files in this project's .claude folder" option.

## Auto mode classifier

Decision order: (1) allow/ask/deny rules resolve first (exceptions: protected paths, critical rm, per-command domains go on); (2) read-only actions and edits in working dir auto-approved; (3) everything else to classifier.

Classifier tiers: `hard_deny` blocks unconditionally; `soft_deny` blocks unless an `allow` exception or explicit user intent ("force-push this branch", not "clean up the repo").

- Scopes are additive: a developer `allow` can override an org `soft_deny`. For hard org blocks use managed `permissions.deny`.
- Each list is independent: setting only `environment` keeps default `allow`/`soft_deny`/`hard_deny`.
- Default trust: working directory and the repo's configured remotes only. Pushing to your org or a team bucket is blocked until listed in `environment`.
- Environment trust slots: Trusted repo, Source control, Trusted internal domains, Trusted cloud buckets, Key internal services, Internal package registry. Sensitivity: Sensitive data locations & audiences, Sensitive remote targets (default: `prod`/`production` as a whole word), Protected IaC scopes.
- `classifyAllShell: true` suspends narrow Bash/PowerShell allow rules in auto mode (slower).
- `claude auto-mode defaults --label 'Git Destructive'` prints one rule. `reset` touches only `~/.claude/settings.json` (`--yes` skips confirm).
- Classifier sees user messages, tool calls, CLAUDE.md; tool results are stripped.
- Subagent `permissionMode` frontmatter is ignored in auto mode.
- In `-p` without `--permission-prompt-tool`, reaching the block threshold doesn't stop the run.

```json
{
  "autoMode": {
    "environment": [
      "$defaults",
      "Source control: github.example.com/acme-corp and all repos under it",
      "Trusted cloud buckets: s3://acme-build-artifacts"
    ],
    "soft_deny": ["$defaults", "Never run database migrations outside the migrations CLI"]
  }
}
```

## Sandbox detail

| Access | Default | Change with |
| :- | :- | :- |
| Writes | working dir, per-user temp, added dirs; protected paths denied | `filesystem.allowWrite`, `filesystem.denyWrite` |
| Reads | most of the machine incl. `~/.ssh`, `~/.aws/credentials` | `filesystem.denyRead`, `credentials` |
| Network | proxy only; allowlist starts empty | `network.allowedDomains`, `network.deniedDomains` |
| Env vars | inherited, including secrets | `credentials`, `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` |

- Auto-allow mode (`autoAllowBashIfSandboxed`): sandboxed commands run without prompt even in Manual. Still apply: deny rules, content ask rules like `Bash(git push *)`, critical-path rm. A bare `Bash` ask rule is skipped for sandboxed commands (not in plan mode). `FOO=bar npm test`, `make CC=clang`, `eval "ls"` still go through the permission flow; `Bash(eval *)` doesn't fix eval, write the exact rule.
- Unsandboxed retry (`dangerouslyDisableSandbox`): bypass runs it, Manual/acceptEdits prompt "Bash command (unsandboxed)", auto sends to classifier, dontAsk denies. `allowUnsandboxedCommands: false` disables it; a `false` in user/`--settings`/managed beats a project `true`. Set in managed or `--settings`, the sandbox becomes admin-required and repo settings that loosen it are ignored.
- `excludedCommands`: same syntax as `Bash(...)`; `docker` alone matches only bare `docker`, use `docker *`. Every command in a chained call must match. Redirects, `cd`, `$(...)` keep the call sandboxed. Excluded commands run with full access.
- Filesystem arrays merge across scopes. `allowRead` re-opens inside a `denyRead`; narrower path wins. On Linux an `allowWrite` path that doesn't exist yet has no effect.
- `filesystem.disabled: true` drops filesystem isolation, keeps network.
- `credentials.files` / `credentials.envVars` entries with `mode: "deny"` (or `"mask"`); no built-in credential deny list.
- Network: tools that ignore proxy variables (plain `ssh`, most DB drivers) can't connect; UDP/QUIC/ICMP can't leave. Hostnames resolving only to local addresses (incl. `169.254.169.254`) are refused; add the IP like `"127.0.0.1:8080"`. IPv6 in brackets: `"[::1]:443"`.
- Prompt answer "Yes" allows the host for the session; "don't ask again" saves a `WebFetch(domain:...)` allow rule to local settings.
- `network.strictAllowlist: true` (user/managed/`--settings`, v2.1.219+) refuses non-listed hosts instead of prompting; no effect from repo settings. `allowManagedDomainsOnly` (managed) honors only managed domains.
- Sandbox has its own write-protected paths (`.claude` settings, skills, agents, hooks, `.mcp.json`, shell rc files, `.git/hooks`, `~/.claude`); `allowWrite` or `Edit` allow can't open them.
- `/sandbox` errors with `Sandbox settings can't be changed here` when `enabled`/`autoAllowBashIfSandboxed`/`allowUnsandboxedCommands` is set above local settings.
- Test it by asking Claude (not typing at the shell prompt) to run `touch ~/sandbox-probe` and `curl --noproxy '*' https://example.com`; both should fail.

Hosts outside the allowlist, by mode: bypass allowed; Manual/acceptEdits/plan prompt; auto refused unless the command listed the host and the classifier approved; dontAsk refused. `deniedDomains` refused in every mode.

Permission rules that feed the sandbox: `Edit` allow rules grant writes like `allowWrite`; `Read`/`Edit` deny rules block paths; `WebFetch(domain:...)` rules feed domain lists. All are merged into the final sandbox config.

One-session sandbox: `claude --settings '{"sandbox": {"enabled": true, "allowUnsandboxedCommands": false}}'`.
