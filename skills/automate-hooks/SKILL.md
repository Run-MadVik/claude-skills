---
name: automate-hooks
description: Designs, writes, tests and debugs Claude Code hooks (settings.json PreToolUse/PostToolUse/Stop/SessionStart/Notification etc.) - picking the event, matcher, exit code vs JSON output. Use when the user says "add a hook", "every time Claude edits", "block Claude from", "auto-format", "notify me when", or a hook doesn't fire.
metadata:
  source: https://code.claude.com/docs/en/hooks.md
  verified: 2026-11-25
---

# Automate with hooks

## Rules that bite
- **Exit 2 blocks; exit 1 does not.** Any non-0/2 exit is a non-blocking error and the action proceeds. For fail-closed policy add `"onFailure": "block"` (v2.1.295+; timeouts and crashes otherwise let the call through). It is not applied to Stop, SubagentStop, TaskCompleted, TeammateIdle, or async hooks.
- Use **either** exit codes (stderr = reason) **or** exit 0 + one JSON object on stdout. Never both.
- Decision fields (`permissionDecision`, `additionalContext`, `updatedInput`) go under `hookSpecificOutput` with `hookEventName`. At top level they are silently ignored.
- Stdout counts as JSON only if it is exactly one object. Build it with `jq -nc --arg`, never string concat. A shell profile `echo` (Git Bash / `BASH_ENV`) silently breaks it: guard with `if [[ $- == *i* ]]`.
- `if` (e.g. `"Bash(git *)"`) only works on PreToolUse, PostToolUse, PostToolUseFailure, PermissionRequest, PermissionDenied. On any other event the hook **never runs**.
- Matchers are case-sensitive. Letters/digits/`_ - , |` and spaces = exact list (`Edit|Write`); anything else = unanchored regex. MCP: `mcp__server__.*` (bare `mcp__server` matches nothing).
- Stop/SubagentStop hooks that block must check `stop_hook_active` and exit 0 when true. Hard cap: 8 consecutive blocks.
- PostToolUse can't undo; the tool already ran. Use PreToolUse to prevent.
- A PreToolUse deny on Edit/Write doesn't stop `Bash` writing the file. Pair with `permissions.deny` or the sandbox for real protection.
- PreToolUse exit 0 does not approve. It falls through to normal permissions. `deny` wins over every mode, even `bypassPermissions`.
- `prompt`/`agent` hooks are model judgment, not enforcement. Use `command`/`http`/`mcp_tool` for must-hold rules.
- Write `additionalContext` as plain facts. Imperative "SYSTEM:" text can trip injection defenses.

## Steps
1. **Should it be a hook?** Yes if it must happen every time, at a fixed lifecycle point (format, block, notify, inject context, gate stop). Preferences and judgment calls belong in CLAUDE.md or a skill.
2. **Pick the event + matcher** from [reference.md](reference.md#events). The common ones:
   - Prevent or rewrite a tool call: `PreToolUse` (matcher = tool name)
   - React after an edit (format, lint, log): `PostToolUse` `Edit|Write`
   - Don't let Claude finish until a check passes: `Stop`
   - Inject context at start or after compaction: `SessionStart` (`startup|resume|clear|compact`)
   - Desktop ping: `Notification` (`permission_prompt|idle_prompt`)
   - Auto-answer a permission dialog: `PermissionRequest`
   - Validate or augment the prompt: `UserPromptSubmit`
3. **Pick the scope**: `~/.claude/settings.json` (just me, all projects), `.claude/settings.json` (team, committed), `.claude/settings.local.json` (me, this repo), or skill/subagent frontmatter `hooks:` (only while active). Read the file first and merge into its existing `hooks` object. Never overwrite it. (The bundled `/update-config` skill does this edit for simple cases.)
4. **Write the handler.**
   - One-liners inline. Anything with a branch goes in `.claude/hooks/<name>.sh`, then `chmod +x`.
   - Reference it via `"command": "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/x.sh"`, or exec form `"command": "bash", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/x.sh"]`.
   - Read stdin once: `INPUT=$(cat)`, then `jq -r '.tool_input.file_path // empty'`.
   - Narrow the matcher with `if` instead of filtering inside the script.
   - Start background work with `>/dev/null 2>&1 &` after printing the decision.
5. **Test before trusting.** Pipe a fake payload in and check the exit code: `echo '{"tool_name":"Bash","tool_input":{"command":"rm -rf x"}}' | .claude/hooks/x.sh; echo "exit=$?"`. Test both the block path and the allow path. If the output is JSON, pipe it through `jq .`.
6. **Verify live.** Run `/hooks` to confirm the hook is listed under the right event and source. Trigger it once for real. Ctrl+O shows the hook outcome in the transcript.
7. **Report** the file changed, the event/matcher, the test commands that ran with their output, and any bypass that remains (e.g. Bash can still write the file).

## Not firing / misbehaving
Check in this order:
1. `/hooks`: is it listed? If not, the settings JSON is invalid (trailing comma, comment) or the file watcher hasn't picked it up. Wait or restart.
2. Matcher case, or `if` used on an unsupported event.
3. `chmod +x`, the path, and `jq` installed.
4. Run `claude --debug-file /tmp/h.log` (or `/debug` mid-session) and grep the log for `Hook output does not start with {` (a profile echo) or `unrecognized keys` (fields at the wrong level).
5. `disableAllHooks` is set, or `allowManagedHooksOnly` is on.

Field-by-field I/O, all events, env vars and recipes: [reference.md](reference.md).
