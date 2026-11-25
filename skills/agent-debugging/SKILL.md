---
name: agent-debugging
description: Debugs a failing or looping agent run by evidence - capture trace, diagnose by layer (API, harness, tools, context, model), one contained fix, report. Claude API, Agent SDK, Claude Code, LangGraph. Use when "my agent is stuck", "agent keeps looping", "tool_use 400 error".
metadata:
  source: https://code.claude.com/docs/en/agent-sdk/agent-loop.md
  also: https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons.md https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls.md https://code.claude.com/docs/en/sessions.md https://code.claude.com/docs/en/cli-reference.md https://docs.langchain.com/oss/python/langgraph/use-time-travel.md https://docs.langchain.com/oss/python/langgraph/interrupts.md
  verified: 2026-11-25
---

# Agent debugging

Don't retry with new wording. Capture, classify, run one discriminating check, then change one thing.

## 1. Capture (before touching anything)
Get the real trace, not a memory of it:
- **Messages API**: the full `messages` array, plus each response's `stop_reason`, `usage`, and request ID.
- **Agent SDK**: every streamed message. Note `ResultMessage.subtype`, `num_turns`, `total_cost_usd`, `session_id`, and any `compact_boundary` system message (context was compacted).
- **Claude Code**: the transcript JSONL at `~/.claude/projects/<project>/<session-id>.jsonl` (kept 30 days by default, see `cleanupPeriodDays`). For headless runs use `--output-format stream-json --verbose`, plus `--include-hook-events` for hooks and `--forward-subagent-text` for subagent text. For MCP or startup problems use `--debug='mcp,startup'` or `--debug-file <path>`.
- **LangGraph**: `graph.get_state_history(config)` for the thread. Each checkpoint has `next` and `checkpoint_id`. Plus the LangSmith trace if you have one.

Write it down:
```
Goal: <one sentence>   Last good step: <n>   First bad step: <n>
Failing call: <tool/node + args>   Error: <exact text>
Repeating pattern: <same call x N? same error?>   Env assumptions to verify: <cwd, branch, service, env var>
```

## 2. Diagnose by layer (top to bottom; stop at the first hit)
| Layer | Symptom | Check |
|---|---|---|
| API contract | 400 "tool_use ids were found without tool_result blocks immediately after" | a message sits between `tool_use` and `tool_result`, text comes before results, or parallel results are split across messages |
| API contract | empty `end_turn` (2-3 tokens) | you append text after tool results, or resent a finished turn unchanged |
| API contract | half a tool call or a cut-off answer | `stop_reason` is `max_tokens` or `model_context_window_exceeded`, and the loop treated it as done |
| API contract | loop stops mid-web-search | `pause_turn` not handled: send the assistant content back |
| Harness limits | run ends with no answer | `error_max_turns` (remember the +1 turn for the final reply), `error_max_budget_usd`, or `GraphRecursionError` |
| Harness state | LangGraph "forgets" or restarts | new or different `thread_id`, `InMemorySaver` across a restart, missing checkpointer |
| Harness state | duplicate writes after approval | node re-ran from the top on resume, and a side effect sits before `interrupt()` |
| Harness state | interrupt never pauses | `interrupt()` inside a bare `try/except`, or interrupts skipped conditionally (index mismatch) |
| Tools | same call repeated | error text isn't actionable, result is ambiguous or empty, or no `is_error` flag set |
| Tools | wrong tool chosen | overlapping descriptions, more than 30-50 tools loaded, vague parameter names |
| Tools | env mismatch | wrong cwd, branch, port, or missing env var. Verify with a direct command, not a guess |
| Context | ignores instructions late in run | compaction dropped them (look for `compact_boundary`), or a huge tool output buried them |
| Context | follows text from a file or web page | prompt injection, so treat it as a security bug (`/kit:agent-security`) |
| Model | wrong reasoning given correct inputs | only now: improve the prompt or examples, or change the model |

Most "model" failures turn out to be harness or tool failures. Clear the upper layers before blaming the model.

## 3. Contained recovery
- Change one thing, the smallest one that tests the diagnosis: one tool description, one error message, one cap, one node.
- Reproduce deterministically first. Replay the captured `messages` (API), `--resume <session>` (Claude Code), or replay or fork from a checkpoint in LangGraph (`invoke(None, checkpoint_config)`; `update_state` forks and never rolls back).
- Re-check world state (files, git status, DB rows, service health) instead of trusting the transcript's claims.
- Transient (429, 5xx, timeout) means backoff with a cap. Deterministic means a fix, never a retry.
- Unknown write outcome (timeout on a mutating call): read back before retrying.
- Don't claim fixes you can't execute. "Reset agent state" or "updated harness config" counts only if a real tool call did it.

## 4. Report
```
Failure: <pattern>   Layer: <api|harness|tools|context|model>
Root cause: <evidence: line/step in trace>
Fix: <the one change>   Proof: <command + output, or replayed trace now passes>
Result: fixed | partial | blocked   Prevent: <eval case / hook / tool-description change to add>
```
Turn every fixed failure into a regression eval case (`/kit:eval-harness`). If it was a loop runaway, add the missing breaker (`/kit:loop-design-check`).

## Related
- Hook not firing or JSON ignored: `automate-hooks`. MCP server won't connect: `setup-mcp`. Headless flags: `run-headless`.
