# Workflows reference (from code.claude.com/docs/en/workflows)

## Limits
- 16 concurrent agents by default (lower on fewer CPUs). `CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS` = 1-256 (v2.1.269+).
- 1,000 agents per run; 4,096 items per `parallel()`/`pipeline()` call.
- Large-workflow warning above 25 agents (or the size-guideline count) or 1.5M projected tokens. Advisory only; hidden with ultracode.
- Schema output: 5 validation retries (`MAX_STRUCTURED_OUTPUT_RETRIES`). A contradictory schema fails before the agent starts.

## Stalls
- No output for too long → agent restarts from the same prompt, `(retry 1)`. Max 5 restarts; 6th stall fails the call.
- `agent stalled on all 6 attempts` → raise `stallMs` or `CLAUDE_ASYNC_AGENT_STALL_TIMEOUT_MS` (global, also hits normal subagents).
- `agent lost its reply on all 6 attempts` → streaming watchdog; tune `CLAUDE_STREAM_IDLE_TIMEOUT_MS`.
- Inside `parallel`/`pipeline` a failure becomes `null`; awaited directly it ends the run.
- A restarted attempt keeps file changes from the stalled one but not its transcript.

## Permissions
- Auto mode: asked on first launch only (skipped with ultracode). Manual/accept-edits: every run unless "don't ask again" (saved/bundled/plugin workflows only). Bypass: never.
- `claude -p` / SDK: normal permission evaluation. Allow with `Workflow` or `Workflow(name)` rule, auto/bypass mode, a `PreToolUse` hook returning `allow` (not enough in plan mode), `--permission-prompt-tool`, or SDK `canUseTool`.
- Subagents use normal permission rules. Scripts outside the working dir need `/add-dir` or a Read allow rule.

## Resume details
- Completed → cached result. Running when stopped → starts over. Failed (or stopped with `x`) → reruns plus every later-started agent. Usage-limit failure (v2.1.318+) → reruns; others cached unless a later agent already returned.
- Example: A,B,C,D with B failed → A cached; B,C,D rerun.
- Agents from a stopped run must exit before relaunch.
- Cloud sessions keep results with the conversation.

## Usage-limit pause conditions
Subscription without usage billing, interactive terminal or local Code tab (not `-p`, SDK, background, Remote Control, SSH, WSL, scheduled), `autoContinueAtUsageLimit` on, reset within 24h, fewer than 2 prior waits.

## Settings / env
- Size guideline: `/config workflowSizeGuideline=small|medium|large|unrestricted` or settings key (settings file wins).
- Disable: `/config` "Dynamic workflows", `"disableWorkflows": true`, or `CLAUDE_CODE_DISABLE_WORKFLOWS=1`. Managed settings disable org-wide.
- Keyword trigger: `workflowKeywordTriggerEnabled`. Session default: `ultracode` setting.
- Cache: workflow cache TTL 5 min; `subagentPromptCacheTtl: "1h"` for longer (costs more on API). Fan-out holds followers until the first response, cap `CLAUDE_CODE_WORKFLOW_PREFIX_STAGGER_MS` (default 5000, 0 off).
- Model: the stage's named model, else the session model. Check `/model` before big runs.

## Saved workflows
- Project `.claude/workflows/` (closest to cwd wins; beats personal on name clash), personal `~/.claude/workflows/` (or `$CLAUDE_CONFIG_DIR/workflows/`), plugin `workflows/` dir or manifest `workflows` field.
- Keep `meta` a pure literal or `/name` disappears from autocomplete. After editing a saved script: `/reload-skills`, then `/name`.
- Unsaved run scripts live under the session dir in `~/.claude/projects/`.
