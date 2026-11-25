---
name: agent-harness-construction
description: Designs agent tools and action space - names, descriptions, observation/error formats, pagination, idempotency, tool count - for Claude API, Agent SDK, MCP, LangGraph. Use when "design tools for my agent", "agent picks the wrong tool", "tool output too big", "tool_use error".
metadata:
  source: https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls.md
  also: https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools.md https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons.md https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool.md https://www.anthropic.com/engineering/writing-tools-for-agents https://code.claude.com/docs/en/mcp.md https://docs.langchain.com/oss/python/langgraph/interrupts.md
  verified: 2026-11-25
---

# Agent harness construction

The model is only as good as its action space and what tools return. Fix tools before prompts.

## Action space
- Build a few tools around high-impact workflows, not one per API endpoint. `search_contacts` beats `list_contacts`; `schedule_event` (finds availability and books) beats `list_users` + `list_events` + `create_event`.
- Tool selection accuracy degrades past 30-50 available tools. Beyond that, use the tool search tool (`defer_loading: true`, up to 10,000 deferred tools per request) or split across subagents.
- Namespace by service and resource: `github_list_prs`, `asana_projects_search`. Prefix vs suffix namespacing measurably changes results: pick by eval, not taste.
- Keep high-risk operations (deploy, migrate, delete, grant) as separate narrow tools so they can be permission-gated alone. Never fold them into a generic `run`/`execute` tool.
- Name parameters unambiguously: `user_id`, not `user`. Enforce with a strict schema; add `strict: true` for guaranteed schema conformance on custom tools.

## Descriptions
- The description is the biggest lever on tool performance. Write at least 3-4 sentences: what it does, when to use it (and when not), what each parameter means, what it does NOT return, caveats.
- Write it for a new hire: spell out query syntax, niche terms, relationships between resources.
- Use `input_examples` for nested or format-sensitive inputs. Each example must validate against `input_schema`.
- Fix misuse in the description, not the system prompt. Example: Claude kept appending the year to web search queries until the description was changed.
- Changing tool definitions (names, descriptions, params) invalidates the whole prompt cache (`tools` -> `system` -> `messages`). Keep the tool list stable within a session; don't add and remove tools per turn.

## Observations (what tools return)
- Return high-signal fields an agent acts on (`name`, `file_type`, `image_url`), not plumbing (`uuid`, `mime_type`, `256px_image_url`).
- Resolve opaque UUIDs to readable names or a 0-indexed scheme where possible. It measurably cuts hallucinated IDs.
- If the agent needs IDs for follow-up calls, add a `response_format: "concise" | "detailed"` enum instead of always sending everything.
- Any tool that can return a lot needs pagination, range, filter or truncation **with sensible defaults**. When you truncate, say so and say how to narrow ("47 more results; pass `page=2` or add `since=`").
- Claude Code caps MCP tool output at 25,000 tokens by default (`MAX_MCP_OUTPUT_TOKENS`), warns at 10,000, and saves text results over 50,000 chars to a file unless the tool sets `anthropic/maxResultSizeChars`. Design MCP servers to stay under these limits.
- Empty result is not an error, and an error is not an empty result. Never turn malformed upstream output into `[]` + success.

## Errors the agent can act on
- Return the failure as a `tool_result` with `"is_error": true`. Don't raise out of your loop, or the model never sees what broke.
- Write instructive errors: what went wrong and what to try next ("Rate limit exceeded. Retry after 60 seconds.", "`date` must be YYYY-MM-DD, got 03/04"). Never send a bare `failed` or a raw traceback.
- Claude may retry after `is_error`. Cap retries per tool in your loop.
- Server tools (`web_search`, `web_fetch`, `code_execution`, `tool_search`) report errors inside their own result block. Never send `is_error` or a `tool_result` for a `srvtoolu_` ID.

## Idempotency
- Any tool that can be retried, re-run after a crash, or replayed must be idempotent: upsert over insert, client-generated idempotency key over "create".
- If a write times out, reconcile with a read-back before retrying. Never infer failure from a timeout and re-send.

## Claude Messages API loop footguns
- `tool_result` blocks must immediately follow the assistant message with the matching `tool_use` (by `tool_use_id`). No messages in between. Breaking this gives a 400: "tool_use ids were found without tool_result blocks immediately after".
- In that user message the `tool_result` blocks come **first**. Text goes after all of them.
- Parallel calls: return every result in **one** user message, not one message per result.
- Don't append "here's the result" text after tool results by habit. It trains Claude to end its turn early and you get empty `end_turn` responses of 2-3 tokens.
- Branch on every `stop_reason`:
  - `tool_use`: run the tools.
  - `end_turn`: done (check for empty content).
  - `max_tokens`: if the last block is an incomplete `tool_use`, retry with a higher `max_tokens`. Don't execute it.
  - `pause_turn`: a server-tool loop hit its iteration limit (default 10). Send the assistant content back to continue.
  - `refusal`: read `stop_details`, fall back.
  - `model_context_window_exceeded`: output is truncated.
- If you don't need a custom loop, use the SDK tool runner or the Claude Agent SDK, which handle pairing for you.

## LangGraph human-approval gates (`interrupt`)
- `interrupt()` needs a checkpointer and a `thread_id`. Resume with `Command(resume=...)` on the **same** `thread_id`. A new `thread_id` starts an empty thread.
- On resume, the node re-runs from its first line. Put side effects after `interrupt()` or in a separate node, and make anything before it idempotent.
- Don't wrap `interrupt()` in a bare `try/except`. It pauses by raising, and a bare except swallows the pause.
- Multiple interrupts in a node match resume values by index. Never skip one conditionally, and never call one inside `while True`. Use a conditional edge to re-ask.
- The `interrupt()` payload must be JSON-serializable. After a long pause, re-read external state before the mutating step.
- `Command(resume=...)` is the only `Command` meant as graph input. Use a plain input dict to continue a conversation.

## Related
- Grading tool changes: `/kit:eval-harness`. Prompt injection, permissions, exfiltration: `/kit:agent-security`. Stop conditions and budgets: `/kit:loop-design-check`.
- Claude Code subagent definitions: `create-subagent`. Claude Code hooks as tool gates: `automate-hooks`. MCP server config: `setup-mcp`.
