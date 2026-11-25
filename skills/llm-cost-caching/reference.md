# Claude pricing snapshot (USD per million tokens, verified 2026-11-25)

Source: https://platform.claude.com/docs/en/about-claude/pricing. Re-check it before quoting, because prices change.

| Model | Input | 5m write | 1h write | Cache read | Output | Batch in / out |
|---|---|---|---|---|---|---|
| Fable 5.2 / Mythos 5.2 | 8 | 10 | 16 | 0.20 | 40 | 50% of standard |
| Fable 5.1 / Mythos 5.1 | 10 | 12.50 | 20 | 0.25 | 50 | 50% |
| Fable 5 / Mythos 5 | 10 | 12.50 | 20 | 1 | 50 | 50% |
| Opus 5.5 | 4 | 5 | 8 | 0.20 | 20 | 50% |
| Opus 5, 4.8, 4.7, 4.6, 4.5 | 5 | 6.25 | 10 | 0.50 | 25 | 50% |
| Sonnet 5.5 | 2 | 2.50 | 4 | 0.10 | 10 | 50% |
| Sonnet 5 | 2 | 2.50 | 4 | 0.20 | 10 | 50% |
| Sonnet 4.6, 4.5 | 3 | 3.75 | 6 | 0.30 | 15 | 50% |
| Haiku 5.5 (prompt up to 100k) | 0.10 | 0.125 | 0.20 | 0.01 | 0.50 | 0.05 / 0.25 |
| Haiku 5.5 (prompt over 100k) | 0.50 | 0.625 | 1 | 0.05 | 2.50 | 0.25 / 1.25 |
| Haiku 4.5 | 1 | 1.25 | 2 | 0.10 | 5 | 50% |

Mythos 5.x has limited availability. Opus 4.1 and Opus 4 ($15/$75) and Sonnet 4 ($3/$15) are retired, except on some cloud platforms.

## Cost formula for one response

```
cost = ( usage.input_tokens               * input
       + usage.cache_creation_input_tokens * write_rate   # 5m or 1h; split by TTL if mixed
       + usage.cache_read_input_tokens     * read
       + usage.output_tokens               * output ) / 1e6
       * (0.5 if batch) * (1.1 if inference_geo == "us" on 4.6+ models)
```

Savings vs no caching = the same request with every input token billed at `input`. A one-off call that writes the cache costs **more** (1.25x or 2x) than an uncached call. Caching pays off only when the prefix is read again within the TTL.
