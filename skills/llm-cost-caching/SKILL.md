---
name: llm-cost-caching
description: Cuts Claude API cost and latency with prompt caching (breakpoints, TTLs, minimums, invalidation), model routing, budgets, sane retries and the Batch API, plus LangChain/LangGraph caching. Use when "reduce LLM cost", "cache hit rate is 0", "prompt caching", "use the batch API", "too expensive".
metadata:
  source: https://platform.claude.com/docs/en/build-with-claude/prompt-caching
  also: https://platform.claude.com/docs/en/about-claude/pricing https://platform.claude.com/docs/en/build-with-claude/batch-processing https://platform.claude.com/docs/en/api/errors https://docs.langchain.com/oss/python/integrations/chat/anthropic https://docs.langchain.com/oss/python/langgraph/graph-api-nodes
  verified: 2026-11-25
---

# LLM cost and caching (Claude API)

The built-in `claude-api` skill covers SDK basics, model ids and params. This skill covers the cost levers. The prices for each model are in [reference.md](reference.md). Re-check them on the pricing page before you quote them to anyone.

## Prompt caching: rules that bite
- Prefix order is `tools` -> `system` -> `messages`. A change at one level invalidates that level and **everything after it**. Editing a tool definition invalidates the whole cache.
- **Exact match**: hits need 100% identical content up to and including the breakpoint block.
- **Writes happen only at a breakpoint.** On a read, the API looks back **20 blocks** from each breakpoint for an entry that an earlier request *wrote*. It never discovers stable content behind a changing block. So put `cache_control` on the **last block that is identical across requests**, never on the block holding a timestamp or the user message.
- A growing conversation that adds 20 or more blocks between writes misses. Add a second breakpoint earlier from the start. On the Claude API, a run of consecutive `tool_use` blocks counts as one position, and so does a run of `tool_result` blocks.
- Max **4 breakpoints** per request. Breakpoints are free. You pay only for writes and reads.
- **Automatic caching**: a top-level `cache_control` on the request puts the breakpoint on the last cacheable block and moves it forward as the conversation grows. It uses one of the 4 slots, and you get a 400 if all 4 are already explicit or if the last block has an explicit `cache_control` with a different TTL. Bedrock `bedrock-runtime` returns a 400 for top-level `cache_control`, so use block-level breakpoints there.
- A prompt below the minimum is **silently not cached** (no error). The check: `cache_creation_input_tokens == 0 and cache_read_input_tokens == 0`.

| Minimum cacheable tokens | Models (Claude API, Claude Platform on AWS, Google Cloud Google-managed, Foundry) |
|---|---|
| 512 | Fable 5 / 5.1 / 5.2, Mythos 5 / 5.1 / 5.2, Opus 5 / 5.5, Sonnet 5.5, Haiku 5.5 |
| 1,024 | Opus 4.8, Sonnet 5, Sonnet 4.6, Sonnet 4.5, Opus 4.1, Opus 4, Sonnet 4 |
| 2,048 | Mythos Preview, Opus 4.7 |
| 4,096 | Opus 4.6, Opus 4.5, Haiku 4.5 |
Bedrock `bedrock-mantle` has its own minimums. See the AWS docs.

- **TTL**: `{"type": "ephemeral"}` is 5 minutes. `{"type": "ephemeral", "ttl": "1h"}` is 1 hour. The lifetime counts from the **start** of the request that reads or writes the entry, so a 4-minute stream leaves about 1 minute to start the next call. Each hit refreshes it for free. When you mix TTLs, 1h entries must come **before** 5m entries.
- **Price multipliers** (on base input): a 5m write costs 1.25x, a 1h write 2x, a read 0.1x. Exceptions: reads cost **0.05x** on Opus 5.5 and Sonnet 5.5, and **0.025x** on Fable and Mythos 5.1/5.2. The multipliers stack with the Batch discount and with data residency (`inference_geo: "us"` is 1.1x on 4.6+ models).
- **Other invalidators**: `tool_choice` changes, adding or removing images, the thinking config, and `output_config.effort` invalidate message blocks, and on some models tools and system too. A `speed` (fast mode) change invalidates system and messages. Changing `output_config.format` (structured outputs) invalidates the thread's cache. On Fable/Mythos 5.x, Opus 4.8/5/5.5, Sonnet 5.5 and Haiku 5.5, add a mid-conversation instruction as a `{"role": "system"}` message in `messages`, not by editing top-level `system`. This keeps the prefix. It does not work on Sonnet 5.
- What can't be cached directly: thinking blocks (they ride along in earlier assistant turns and bill as input when read), sub-blocks such as citations (cache the parent document), and empty text blocks.
- Caches are isolated per **organization**, and also per **workspace** on the Claude API, Claude Platform on AWS and Foundry. A dev and a prod workspace never share a cache.
- Accounting: `total_input = cache_read_input_tokens + cache_creation_input_tokens + input_tokens`. `input_tokens` counts **only the tokens after the last breakpoint**. Report the token hit rate as `cache_read / total_input`.
- Debug misses: diff two consecutive request bodies byte-for-byte. The usual culprits are dict key order in tool schemas, a `datetime.now()` in system, a changed `tool_choice`, and a breakpoint that moved. The API's cache diagnostics feature reports where the prefix diverged.

## Model routing and budgets
- Route by task and measured quality, not by prompt length alone. Run the eval set (`/kit:eval-harness`) on the cheap model first and escalate only the slices that fail. Keep model ids in config, not scattered literals.
- Claude 4.7+ models (and Mythos Preview) use a tokenizer that produces **about 30% more tokens** for the same text. Re-measure the cost when you migrate, and count with the token-counting endpoint for the target model.
- Haiku 5.5 has **tiered pricing**: a prompt over 100k tokens (cache reads and writes count) pays the higher rate for the whole request. Other 4.6+ models bill the full 1M context at the standard rate.
- Budget guard: compute the cost from `usage` on every response (all four token fields at their own rates) and check the remaining budget *before* the next call. Use a per-run cap plus a per-tenant cap. A spend limit you set returns a **400**, and a tier spend cap returns a **429 with no `retry-after`** that keeps failing. Don't retry those.

## Retries
- The SDK already retries **2 times** (3 attempts) on connection errors, timeouts, 408, 409, 429 and 5xx (including 529 overloaded). It obeys `x-should-retry` and `retry-after`, otherwise backing off 0.5-8 s. Don't wrap it in another retry loop. Either set `max_retries` on the client or set it to 0 and own the policy.
- The SDK does **not** retry an error that occurs mid-stream. Handle it yourself.
- Never retry 400/401/403/404/413. Log `request_id` from every error.

## Batch API (Message Batches)
- 50% off every token category. Most batches finish under 1 hour, the hard limit is 24 h, and unfinished requests **expire**. Limits are 100,000 requests or 256 MB per batch. Results stay available for 29 days from **creation**.
- Results come back **in any order**, so match them on `custom_id`.
- Caching stacks with the batch discount, but hits are best-effort (30-98% observed). Use the **1h TTL** for a shared prefix across a batch.
- Structured outputs work in batches.

## LangChain / LangGraph
- `ChatAnthropic`: pass `cache_control={"type": "ephemeral"}` (optionally `"ttl": "1h"`) to `.invoke()` for automatic caching, or put `cache_control` on content blocks. For tools, use `@tool(..., extras={"cache_control": {"type": "ephemeral"}})`. Hits show in `usage_metadata["input_token_details"]["cache_read"]` / `["cache_creation"]`.
- In agents, use `AnthropicPromptCachingMiddleware(ttl="5m"|"1h", min_messages_to_cache=0, unsupported_model_behavior="warn"|"ignore"|"raise")` from `langchain_anthropic.middleware`.
- LangGraph **node caching** (`builder.compile(cache=InMemoryCache())` plus `add_node(..., cache_policy=CachePolicy(ttl=seconds, key_func=...))`) memoizes node *results* by input. It is not prompt caching. `ttl` is in seconds, and an omitted TTL means **never expires**. The default key is a pickle hash of the input, so pass `key_func` when the state holds unpicklable or volatile fields. `SqliteCache` persists across processes.
