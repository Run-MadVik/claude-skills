# Hooks reference

Source: https://code.claude.com/docs/en/hooks-guide and /docs/en/hooks. Re-check docs for fields not listed here.

## Config shape
```json
{ "hooks": { "PreToolUse": [ { "matcher": "Bash", "hooks": [
  { "type": "command", "if": "Bash(rm *)", "command": "bash",
    "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/block-rm.sh"], "timeout": 30 } ] } ] } }
```
Event -> matcher groups -> handlers. Entries merge across every settings level. An identical handler appearing in several files runs once. All matching hooks run in parallel and each one finishes: a deny from one doesn't stop another's side effects. Several `updatedInput` rewrites are not merged.

Locations: `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`, managed policy, plugin `hooks/hooks.json`, skill/subagent frontmatter (a subagent's `Stop` becomes `SubagentStop`). Disable everything with `"disableAllHooks": true`. There is no per-hook disable; delete the entry.

## Handler types
Fields shared by all types: `type`, `if`, `timeout` (seconds), `statusMessage`, `once` (skill frontmatter only).
- `command`: `command`; `args` (selects exec form, no shell); `async`; `asyncRewake` (runs in the background, and exit 2 wakes Claude); `shell` (`bash` or `powershell`); `onFailure` (`continue` or `block`). Default timeout 600 s.
- `http`: `url`, `headers` (env vars resolve only if listed in `allowedEnvVars`), `onFailure`. Receives the input as a POST body. A 2xx JSON reply uses the same schema as a command hook.
- `mcp_tool`: `server`, `tool`, `input` (`"${tool_input.file_path}"` substitution). Doesn't run on `Setup` or on startup `SessionStart`.
- `prompt`: `prompt` (`$ARGUMENTS` = the input JSON), `model`. The model replies `{"ok": true}` or `{"ok": false, "reason": "..."}`. Default timeout 30 s.
- `agent` (experimental): like `prompt`, but gets up to 50 tool turns. Default timeout 60 s.

Shorter timeouts apply on some events: 30 s for UserPromptSubmit and Pre/PostModelSwitch, 10 s for MessageDisplay. SessionEnd hooks share a 1.5 s budget, capped at 60 s.

## Events
| Event | Matcher | Can block | Notes |
|---|---|---|---|
| SessionStart | `startup\|resume\|clear\|compact\|fork` | no | stdout becomes context; `CLAUDE_ENV_FILE` is available |
| Setup | `init\|maintenance` | no | `--init`/`--maintenance` |
| UserPromptSubmit | none | yes | stdout becomes context; can't rewrite the prompt |
| UserPromptExpansion | command name | yes | slash command / MCP prompt |
| PreSkillShellCommand | `Bash\|PowerShell` | yes | a skill's `` !`cmd` `` |
| PreToolUse | tool name | yes | allow/deny/ask/defer, `updatedInput` |
| PermissionRequest | tool name | via JSON only | exit 2 is not read |
| PermissionDenied | tool name | no | `retry: true` |
| PostToolUse | tool name | feedback only | `updatedToolOutput` |
| PostToolUseFailure | tool name | feedback only | |
| PostToolBatch | none | yes | after a parallel batch |
| Notification | `permission_prompt\|idle_prompt\|auth_success`... | no | |
| MessageDisplay | none | no | `displayContent` changes only what is displayed |
| SubagentStart / SubagentStop | agent type | no / yes | |
| TaskCreated / TaskCompleted | none | yes | |
| Stop | none | yes | not fired on user interrupt |
| StopFailure | error type | no | API-error end of turn |
| TeammateIdle | none | yes | agent teams |
| InstructionsLoaded | load reason | no | logs which CLAUDE.md/rules files loaded |
| ConfigChange | `user_settings\|project_settings\|local_settings\|policy_settings\|skills` | yes | except policy |
| CwdChanged / DirectoryAdded / FileChanged | - / reason / filenames | no | |
| WorktreeCreate / WorktreeRemove | none | yes | replaces the default git behavior; prints the path |
| PreCompact / PostCompact | `manual\|auto` | yes / no | PreCompact stdout becomes compaction instructions |
| PreModelSwitch / PostModelSwitch | - | yes / no | |
| Elicitation / ElicitationResult | MCP server | yes | |
| SessionEnd | `clear\|resume\|logout\|prompt_input_exit\|other` | no | short budget |

## Stdin
Common to all events: `session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode`, `effort.level`, `hook_event_name`, and `agent_id`/`agent_type` inside a subagent.
- PreToolUse: `tool_name`, `tool_input`, `tool_use_id`. `file_path` is always absolute (Windows uses backslashes: `FILE_PATH="${FILE_PATH//\\//}"`).
- PostToolUse: adds `tool_response`, `duration_ms`. PostToolUseFailure: `error`, `is_interrupt`.
- UserPromptSubmit: `prompt`. SessionStart: `source`, `model`.
- Stop/SubagentStop: `stop_hook_active`, `last_assistant_message`, `background_tasks`.
- Notification: `message`, `title`, `notification_type`.
- There is no `$CLAUDE_MODEL`.

## Output
- Universal fields: `continue: false` + `stopReason` (halts Claude entirely), `systemMessage` (a warning shown to the user), `terminalSequence` (an OSC notify sequence).
- Top-level `decision: "block"` + `reason`: UserPromptSubmit, PostToolUse(+Failure), PostToolBatch, Stop, SubagentStop, ConfigChange, PreCompact, Task*, TeammateIdle.
- `hookSpecificOutput` (always include `hookEventName`):
  - PreToolUse: `permissionDecision` (precedence deny > defer > ask > allow), `permissionDecisionReason`, `updatedInput` (replaces the whole input), `additionalContext`
  - PermissionRequest: `decision: {behavior: allow|deny, updatedInput, updatedPermissions, message, interrupt}`
  - PostToolUse: `additionalContext`, `updatedToolOutput`
  - UserPromptSubmit: `additionalContext`, `sessionTitle`, `suppressOriginalPrompt`
  - SessionStart: `additionalContext`, `sessionTitle`, `watchPaths`, `reloadSkills`, `initialUserMessage` (`-p` only)
  - Stop: `additionalContext` (non-error feedback)
- Strings are capped at 10,000 chars. Past the cap, the rest goes to a file and Claude sees a 2,000-char preview.

## Env vars
`CLAUDE_PROJECT_DIR` (the original root, even in worktrees; use the `cwd` input for the current dir), `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA`, `CLAUDE_ENV_FILE` (SessionStart/Setup/CwdChanged/FileChanged: append `export X=y` lines), `CLAUDE_EFFORT`, `CLAUDE_CODE_REMOTE`, `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` (default 8).

## Recipes
Each recipe below shows only the inner hook entry.

Auto-format (PostToolUse, `Edit|Write`):
`f=$(jq -r '.tool_input.file_path') && npx prettier --write --ignore-unknown "$f"`

Gate the stop on a typecheck (Stop):
`pnpm tsc --noEmit 1>&2 || exit 2`. For a script, first check `stop_hook_active`:
```bash
INPUT=$(cat); [ "$(jq -r .stop_hook_active <<<"$INPUT")" = true ] && exit 0
```

Protect files (PreToolUse, `Edit|Write`, `.claude/hooks/protect-files.sh`):
```bash
#!/bin/bash
FILE_PATH=$(jq -r '.tool_input.file_path // empty'); FILE_PATH="${FILE_PATH//\\//}"
for p in ".env" "package-lock.json" ".git/"; do
  [[ "$FILE_PATH" == *"$p"* ]] && { echo "Blocked: $FILE_PATH matches '$p'" >&2; exit 2; }
done
exit 0
```

Deny via JSON (PreToolUse, `Bash`, `"if": "Bash(rm *)"`):
```bash
jq -nc '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:"Destructive command blocked by hook"}}'
```

Fail-closed policy hook: `"command": "node", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/check.js"], "onFailure": "block"`.

macOS notification (Notification, matcher `""`):
`osascript -e 'display notification "Claude Code needs your attention" with title "Claude Code"'` (Linux: `notify-send 'Claude Code' '...'`)

Re-inject context after compaction (SessionStart, `compact`):
`echo 'Use Bun, not npm. Run bun test before committing.'`

Auto-approve ExitPlanMode (PermissionRequest, `ExitPlanMode`). Keep this matcher narrow:
`jq -c '{hookSpecificOutput: {hookEventName: "PermissionRequest", decision: {behavior: "allow", updatedInput: .tool_input}}}'`

Load direnv on start and cd (SessionStart + CwdChanged, no matcher):
`direnv export bash > "$CLAUDE_ENV_FILE"`

Audit config changes (ConfigChange):
`jq -c '{timestamp: now | todate, source: .source, file: .file_path}' >> ~/claude-config-audit.log`

Log Bash commands (PostToolUse, `Bash`):
`jq -r '.tool_input.command' >> ~/.claude/command-log.txt`

Prompt-based Stop check (model judgment, not enforcement):
`{"type": "prompt", "prompt": "Check if all tasks are complete. If not, respond with {\"ok\": false, \"reason\": \"what remains\"}."}`

HTTP hook: `{"type": "http", "url": "http://localhost:8080/hooks/tool-use", "headers": {"Authorization": "Bearer $MY_TOKEN"}, "allowedEnvVars": ["MY_TOKEN"]}`
