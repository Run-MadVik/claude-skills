---
name: structured-extraction
description: Extracts structured data from text with a regex-first, LLM-fallback pipeline, Claude structured outputs or strict tools, Pydantic validation and confidence routing. Use when "parse these invoices", "extract fields from text", "regex or LLM?", "get JSON out of Claude", "schema is too complex" errors.
metadata:
  source: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
  also: https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools https://platform.claude.com/docs/en/build-with-claude/citations
  verified: 2026-11-25
---

# Structured extraction

## Decide the extractor
- If the input is machine-generated or templated (exports, logs, fixed forms) and a pattern covers over 90% of a real sample, use **regex or a parser first**. It is free, deterministic and testable. Send only the rows that fail to the LLM.
- If the input is human-written, varied in layout, needs semantics ("is this a cancellation request?") or comes from OCR, go **LLM-first** with a schema.
- Measure before you choose. Hand-label 50-200 real samples and report per-field precision and recall for each path. "Regex handles 95%" is a claim until it is measured.
- Pin regex behavior with a golden-file test per format variant. When a new variant appears, add a fixture first.

## Confidence routing (hybrid)
- Score every regex result with **checks that can fail**: required fields present, types parse, cross-field rules hold (line items sum to the total, the date is in range, the id passes its checksum). Don't use a made-up 0.95 float.
- Anything that fails goes to the LLM with the original text **plus the partial regex result**, so the model can fix it. Validate the LLM output through the same Pydantic model.
- Anything that still fails goes to a review queue with the raw input. Never silently drop or default it.
- Log the path (`regex`/`llm`/`review`) for every record. A rising LLM share is the signal that the source format drifted.

## Claude structured outputs (verified facts)
- JSON output uses `output_config={"format": {"type": "json_schema", "schema": ...}}`. In Python, use `client.messages.parse(output_format=MyModel)` and read `response.parsed_output`. `output_format` with a **dict** raises `TypeError` in SDK v1.0+, and the old `output_format` request param is deprecated (it needs a beta header, or you get a 400).
- **Strict tools**: `strict: true` on a tool makes `tool_use.input` match its schema. Use it for agent actions and `output_config.format` for the final answer. Both can go in the same request.
- **Forced tool use is gone on newer models**: `tool_choice` `any`/`tool` returns a **400 on Opus 5.5, Sonnet 5.5, Fable 5.1/5.2 and Mythos 5.1/5.2**, and also with manual extended thinking. The old "fake extraction tool plus forced tool_choice" trick fails there, so use `output_config.format`.
- **Schema subset**: `additionalProperties` must be `false`. Not supported: recursive schemas, `oneOf` (use `anyOf`), `not`, external `$ref`, numeric bounds, `minLength`/`maxLength`, and `minItems` other than 0 or 1. Regex `pattern` supports no lookarounds, backrefs or `\b`. The SDK helpers strip unsupported constraints, move them into the description, and then **validate the response against them**. Raw JSON sent with no helper gets no such check.
- `dict` fields: Python and TS send them as an object with empty `properties`, so **Claude can only return `{}`**. Use a nested model with named fields, or a `list[KeyValue]` for unknown keys.
- **Complexity limits** across all strict schemas in one request: 20 strict tools, **24 optional params**, and **16 union-typed params** (`anyOf` or `["string","null"]`). A schema over the limits returns "Schema is too complex for compilation". To shrink one, make fields required (a nullable required field still counts as a union, so prefer a sentinel), flatten nesting, or split the request.
- **Output order**: required properties come first, then optional ones, each in schema order. Don't rely on key order.
- **Enum casing isn't guaranteed** ("Topic 3" vs "topic 3"), and nothing reports it as an error. Compare case-insensitively, and never define enum values that differ only by case.
- Still check `stop_reason`. With `refusal` (HTTP 200, still billed) or `max_tokens`, the JSON may not match. Raise `max_tokens` and retry.
- A field like "reasoning" or "step-by-step thinking" can trigger a `reasoning_extraction` refusal. Ask for a short `explanation` instead.
- The first call with a new schema pays a grammar compilation cost. The grammar is cached 24 h from last use, and changing the schema **structure** (not names or descriptions) recompiles it. Changing `output_config.format` also invalidates the **prompt cache** for that thread.
- Incompatible: **citations** (400) and assistant **prefill**. For per-field provenance, see the citations doc section "Get structured data with citations". Compatible: batch (50% off), streaming and token counting.

## Pydantic boundary rules
- Validate twice. The API schema guarantees *shape*. Your Pydantic model enforces *business rules* (`Field(ge=0)`, validators, cross-field `model_validator`). Treat a validation failure as a routing event, not a crash.
- Make `None` a valid answer for fields that may be absent, and say so in the field description. Otherwise the model invents a value to satisfy the schema.
- Put an `evidence: str` (a quote from the source) next to high-stakes fields and check in code that `evidence in source_text`. This catches fabricated values cheaply.
- Never `eval` or `exec` extracted content, and never pass it to SQL or shell without parameterization. It counts as untrusted input.
