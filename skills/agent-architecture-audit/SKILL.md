---
name: agent-architecture-audit
description: Audits an LLM agent app layer by layer (prompt, memory, tools, loop, output, hidden repair passes, persistence) for concrete failure modes and how to detect each. Use when "the agent got worse", "works in the console but not in our app", "tools are flaky", or before shipping an agent.
metadata:
  source: https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools
  also: https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons https://platform.claude.com/docs/en/build-with-claude/structured-outputs
  verified: 2026-11-25
---

# Agent architecture audit

This skill is for the agent *product* code (loop, prompts, memory, tools). For Claude Code config (hooks, skills, CLAUDE.md), use `/kit:harness-audit`. For security (prompt injection, egress), use `/kit:agent-security`.

## Method
1. **Falsify the wrapper first.** Replay the failing input as a raw API call: the same model, the system prompt alone, no memory, no history. If the raw call is right, the bug is in a layer below, not in the model. Never blame the model before you run this.
2. Dump the **exact request body** the app sends (log it before `messages.create`). Most findings come from reading the real `system`, `messages` and `tools`, not the template.
3. For each layer below, run the detection step and record `layer, file:line, evidence, failure scenario`.
4. Fix in code before prompt. A prompt rule that code doesn't enforce counts as an open finding.

## Checklist: failure mode, then how to detect it

**1. System prompt**
- Contradictory rules ("always cite" plus "be brief, no citations"). Detect: diff the assembled system prompts across entrypoints and grep for opposing imperatives.
- Per-request data (a timestamp, user name or retrieved docs) at the top of `system` breaks the prompt cache on every call. Detect: `cache_read_input_tokens` is always 0 (see `/kit:llm-cost-caching`).

**2. History and memory**
- Old-topic bleed: a summary or memory from session A gets injected into session B. Detect: find where memory is retrieved and check that it filters by user and session id and by recency.
- The agent's own assertions get stored as facts, so a user's correction loses to an older agent claim. Detect: check the memory write path for a source field (`user` vs `agent`) and for which one wins on conflict.
- The same fact arrives from 3 or more channels (system, memory, history, RAG). Detect: count duplicate spans in the dumped request.
- Unbounded growth. Detect: plot tokens per turn over a long session. If it is linear with no compaction or trimming, flag it.

**3. Tool selection**
- "You MUST call X" exists only in prompt text. Detect: grep the prompts for must/always plus a tool name, then check whether code verifies a `tool_use` block for X before it accepts the answer.
- The code-gate fix depends on the model. `tool_choice: {"type":"any"}` and `{"type":"tool","name":...}` return a **400 on Opus 5.5, Sonnet 5.5, Fable 5.1/5.2 and Mythos 5.1/5.2**, and also with manual extended thinking (`thinking: {type: "enabled"}`). On those, use `auto`, strict tools and a code check that re-prompts or fails. Forced calls on other models emit no text before the `tool_use`.
- Overlapping tools (`search_docs` and `query_kb`). Detect: two descriptions answer the same user intent. Merge them or sharpen the descriptions.
- A `tool_choice` that changes per turn invalidates the cached message blocks.

**4. Tool execution loop**
- Hallucinated execution: the answer claims "I checked the DB" with no matching `tool_use`/`tool_result` pair. Detect: for each claim of an action in the final text, look for the pair in the transcript.
- History-shape errors: `tool_result` blocks must **immediately** follow their `tool_use` turn and come **first** in the user content array, with any text after them. Detect: the API error "tool_use ids were found without tool_result blocks immediately after".
- Swallowed failures: a tool throws, the loop sends "" or skips the result. The correct response is a `tool_result` with `is_error: true` and the message. Then **cap retries**, because the model will call again.
- No iteration cap or wall clock on the loop. Detect: look for `while stop_reason == "tool_use"` with no max-turn limit.
- `stop_reason` is unchecked. `max_tokens` can truncate a `tool_use` block mid-JSON, so retry with a higher `max_tokens`. `pause_turn` (server-tool limit) means you send the assistant content back to continue. `refusal` means you read `stop_details` and maybe use a fallback model. `model_context_window_exceeded` means the output is truncated.

**5. Tool result interpretation**
- Oversized results (a raw 50 KB JSON) bury the field the model needs. Detect: log result token sizes. Return trimmed, labelled fields.
- Errors returned as success-shaped text ("[]" on a timeout). The model reads it as "no data". Detect: grep tool wrappers for `except: return []`.

**6. Output shaping and rendering**
- Logs show a correct answer and the user sees a broken one. Detect: diff the final model text against what the UI or API returns. Look for markdown stripping, JSON re-parsing, streaming chunk joins that split multi-byte characters, and truncation.
- Freeform prose used as an internal protocol between agents. Use JSON schemas (`/kit:structured-extraction`). Structured outputs can still break on `refusal` or `max_tokens`, and enum casing is not guaranteed.

**7. Hidden repair and fallback passes**
- A second LLM call "fixes", "smooths" or re-summarizes the answer, with no contract and no log. Detect: grep for every `messages.create`/`.invoke(`/`chat.completions` call site and map each one to a named stage. An unnamed call site is a finding.
- A fallback model silently replaces the answer after a parse error. Detect: the fallback path logs nothing and has no metric.
- Stacked retries: an SDK client (2 retries by default) inside your own retry loop inside a queue retry multiplies the attempts.

**8. Persistence and caches**
- Stale cached artifacts (yesterday's tool result, an old summary) are reused as live evidence. Detect: cache keys with no TTL or version, and summaries with no source timestamp.
- Response caches keyed on the prompt only (not the model, tools or user) leak data across users or serve answers for the wrong config.

## Severity
- critical: the agent confidently does the wrong *action* (writes, sends, pays) or leaks data across users.
- high: it often degrades correctness (skipped tools, memory bleed).
- medium: correctness survives but the output is fragile or wasteful (duplication, cache misses).
- low: maintainability.

## Output
Findings ranked by severity, one per block: `[severity] layer — file:line — mechanism. Failure: input -> wrong result. Fix: one line.` Then a short **diagnosis** saying which layer corrupted what, and an **ordered fix plan** (code gates, then remove hidden passes, then dedupe context, then memory admission, then rendering). Put no praise first. List the layers you could not inspect under `## Not checked`.
