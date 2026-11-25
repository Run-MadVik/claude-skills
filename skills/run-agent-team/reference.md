# Agent teams reference

Source: https://code.claude.com/docs/en/agent-teams (experimental, off by default).

## Prompt patterns
- **Multi-angle exploration:** "Spawn three teammates to explore this from different angles: one on UX, one on technical architecture, one playing devil's advocate."
- **Parallel review:** "Spawn three teammates to review PR #142: one on security, one on performance, one on test coverage. Have them each review and report findings."
- **Competing hypotheses:** "Spawn 5 teammates to investigate different hypotheses. Have them talk to each other to try to disprove each other's theories, like a scientific debate. Update the findings doc with whatever consensus emerges."
- **Parallel build:** "Spawn 4 teammates to refactor these modules in parallel, one module each. Use Sonnet for each teammate."
- **Plan-gated:** (lead in plan mode) "Spawn an architect teammate to refactor the authentication module."
- **Role from subagent:** "Spawn a teammate using the security-reviewer agent type to audit the auth module."

## Mechanics
- Lead = the main session, fixed for life. One team per session, no nested teams (teammates can't spawn teammates).
- Shared task list: pending / in progress / completed, with dependencies (blocked until deps finish). Lead assigns, or teammates self-claim the next unblocked task (file-locked). Stored at `~/.claude/tasks/{team-name}/`; kept after the session per `cleanupPeriodDays`.
- Messaging: `SendMessage` to one named teammate; broadcast = one message per teammate. Lead gets idle notifications with the teammate's final answer. Teammate messages are not user approval.
- Team config `~/.claude/teams/{team-name}/config.json` is runtime state: never hand-edit; removed at session end.
- With teams enabled, any subagent Claude gives a `name` becomes a teammate (unless fork or `isolation`). Set the env var to `"0"` to stop unwanted teams.

## Model choice order
Spawn prompt model, then the subagent definition's `model`, then `CLAUDE_CODE_SUBAGENT_MODEL`, then the lead's model. Fixed at spawn (`/model`, `/fast` don't apply to a teammate).

## Display
- `teammateMode` in `~/.claude/settings.json`: `"auto"` (split panes in tmux/iTerm2, else in-process), `"tmux"`, `"iterm2"`. Per session: `claude --teammate-mode auto`.
- iTerm2 panes need the `it2` CLI and Settings > General > Magic > Enable Python API.

## In-process controls
| Key | Action |
|---|---|
| Up/Down | select teammate in agent panel |
| Enter | open transcript, message it directly |
| Esc | clear selection; in a transcript, interrupt that teammate's turn |
| x | stop selected teammate |
| Ctrl+T | toggle task list |
| Shift+Tab | cycle viewed teammate's permission mode (plan mode = lead reviews its plan) |

In a teammate view, `/compact`, `/clear`, `/rewind` act on the lead (with confirmation).

## Quality-gate hooks
Exit code 2 blocks and sends feedback:
- `TeammateIdle`: keep a teammate working (e.g. tests still failing).
- `TaskCreated`: reject badly scoped tasks.
- `TaskCompleted`: refuse completion until checks pass.

## Permissions
- Prompts appear in the lead. Pre-approve in settings.
- In-process teammates use the lead's live rules and mode (acceptEdits/auto/bypass apply even if the status shows Manual).
- Split-pane teammates inherit `--tools`/`--disallowedTools` but not `--allowedTools`; use `--settings '{"permissions":{"allow":["Bash(npm *)"]}}'`.

## Limits
- `/resume` and `/rewind` don't restore in-process teammates; tell the lead to spawn new ones.
- Task status can lag; nudge or update manually.
- Shutdown waits for the current tool call.
- In-process teammates can't run background subagents.
- Teammates may stop after errors; check and restart.

## Cost
Tokens scale with active teammates. In-process teammates use the 5-minute cache; `subagentPromptCacheTtl: "1h"` keeps it longer (higher write price).
