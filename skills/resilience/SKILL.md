---
name: resilience
description: Backend failure handling - timeouts on every I/O, retries with backoff+jitter only when idempotent, circuit breakers, cancellation, exception boundaries, asyncio and AbortSignal specifics. Use when "add retries", "this call hangs", "handle API failures", "make this robust", "flaky upstream".
metadata:
  source: https://docs.python.org/3/library/asyncio-task.html
  also: https://nodejs.org/api/globals.html https://requests.readthedocs.io/en/latest/user/advanced/ https://www.python-httpx.org/advanced/timeouts/ https://github.com/nodejs/undici/blob/main/docs/docs/api/Client.md https://docs.python.org/3/library/asyncio-exceptions.html https://tenacity.readthedocs.io/en/latest/ https://github.com/anthropics/anthropic-sdk-python
  verified: 2026-11-25
---

# Resilience: timeouts, retries, failure boundaries

## Timeouts: every network call, explicitly
| Client | Default | Do |
|---|---|---|
| `requests` | **none**: hangs forever | `timeout=(connect, read)` on every call |
| `httpx` | 5s of inactivity | `httpx.Timeout(10.0, connect=3.0)` on the client. Never pass `timeout=None`. |
| Node `fetch` (undici) | connect 10s, headers 300s, body 300s between chunks | `fetch(url, { signal: AbortSignal.timeout(ms) })` |
| Redis / DB drivers | varies, often none | Set socket/connect/statement timeouts in config |
| Anthropic / OpenAI Python SDKs | 10 min timeout, 2 retries | Set `timeout=` and `max_retries=` on the client to fit your request budget |
- An httpx/requests read timeout is per read, **not total**: a slow-drip response can run forever. Cap the total with `asyncio.timeout()` around the call.
- Deadline budget: a request handler with a 10s SLA can't call three upstreams at 10s each. Compute `remaining = deadline - now` and pass it down. Always make inner timeout < outer timeout.
- DB: a statement timeout (`max_execution_time` in MySQL, SELECT only) plus a pool checkout timeout. Pool exhaustion looks like a hang.

## Python asyncio
- `async with asyncio.timeout(s):` (3.11+) cancels the inner task and raises built-in `TimeoutError` **outside** the block. Since 3.11, `asyncio.TimeoutError` is `TimeoutError`. `asyncio.wait_for` has used `timeout()` internally since 3.12.
- Never swallow `asyncio.CancelledError` (a `BaseException` since 3.8; docs: it must almost always be re-raised). `except Exception` doesn't catch it, so don't add a bare `except:`/`except BaseException:` that drops it. If you catch it for cleanup, re-raise.
- `asyncio.TaskGroup` (3.11+) over `gather`: one failure cancels the siblings and raises an `ExceptionGroup`. Handle it with `except* SomeError`. `gather(return_exceptions=False)` leaves the other tasks running.
- Fire-and-forget: keep a strong reference (`tasks.add(t); t.add_done_callback(tasks.discard)`). The loop holds only weak refs, so an unreferenced task can be garbage-collected mid-run.
- Blocking calls (`requests`, sync DB drivers, CPU work) inside `async def` freeze the event loop. Use async clients or `await asyncio.to_thread(fn)`. FastAPI: sync I/O goes in a plain `def` endpoint (threadpool), not `async def`.

## Node / TypeScript
- `AbortSignal.timeout(ms)` (Node 17.3+). Combine with a caller's cancel via `AbortSignal.any([req.signal, AbortSignal.timeout(ms)])` (Node 20.3+). On timeout, `fetch` rejects with a `DOMException` named `TimeoutError`. A manual `controller.abort()` gives `AbortError`. Branch on `err.name`.
- Every `await` on I/O needs a signal or timeout. Pass `signal` through your own functions too.
- Unhandled promise rejections crash Node (`--unhandled-rejections=throw` is the default since v15). Attach `.catch` to every promise you don't await. Use `Promise.allSettled` when partial failure is OK.

## Retries
- Retry only if **all** hold:
  1. The error is transient: connect error, timeout, `429`, `502`, `503`, `504`, DB deadlock (MySQL 1213), serialization failure.
  2. The operation is idempotent: GET, PUT, DELETE, or a POST carrying an `Idempotency-Key`.
  3. Budget remains.
- Never retry `400`/`401`/`403`/`404`/`409`/`422`, or non-idempotent POSTs without a key: the first attempt may have succeeded and only the response was lost.
- Exponential backoff with **full jitter**: `sleep = random.uniform(0, min(cap, base * 2**attempt))`. Without jitter, clients retry in lockstep and re-overload the upstream.
- Honor `Retry-After` on 429/503 (seconds or HTTP-date). It overrides your backoff.
- Retry at **one layer only**. SDK retries plus your retries plus the caller's retries multiply: 3 x 3 x 3 = 27 calls. When wrapping your own loop around an SDK, set the SDK's `max_retries=0` (Anthropic/OpenAI default to 2).
- Cap attempts (3-5) and total elapsed time. Log each retry with the attempt number and cause.
- Python: `tenacity` (`stop_after_attempt`, `wait_random_exponential`, `retry_if_exception_type`). Pass `reraise=True`, otherwise you get a `RetryError` wrapper. Node: `p-retry`, or a small loop. Don't hand-roll a second retry library.

## Circuit breaker / bulkhead
- Add a breaker when a dependency failing slowly would exhaust your threads, connections or event loop. Open after N failures or a failure rate in a window, fail fast while open, then let one probe through when half-open.
- Bulkhead: cap concurrency per dependency (`asyncio.Semaphore(n)`, a separate pool). One slow upstream must not starve the others.
- Fallbacks must be explicit and visible (cached or stale value plus a metric or log). Never silently return empty data as if it were real.

## Exception boundaries
- Catch exceptions at a **boundary** (HTTP handler, task or job runner, message consumer, CLI main), log once with context and trace ID, and map to a response or a retry decision. Don't catch-log-rethrow at every layer: that gives duplicate logs.
- Catch the narrowest type you can handle. `except Exception: pass` and empty `catch {}` are bugs, except in shutdown or cleanup paths with a comment.
- Preserve the cause: Python `raise DomainError(...) from e`, JS `new Error(msg, { cause: e })`.
- Map to HTTP once, at the edge (see `/kit:api-design` for problem+json). Unknown exceptions become `500` with a generic body and a logged trace ID. Never return `str(e)` to clients.
- Background jobs (Celery/Airflow): let unexpected errors raise so the framework records the failure and retries. Catching and returning "ok" hides failures. Make tasks idempotent, since retries and redelivery happen.
- Cleanup: `try/finally` or context managers (`async with`) for connections, locks, temp files.
