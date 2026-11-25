# Celery footguns (5.x, docs for 5.7)

Sources: https://docs.celeryq.dev/en/stable/userguide/tasks.html, /userguide/configuration.html, /userguide/optimizing.html, /getting-started/backends-and-brokers/redis.html (fetched 2026-11-25).

## Delivery semantics
- Default: the message is acked **just before** the task runs, so a crash mid-task loses it (at-most-once).
- `task_acks_late=True` acks after the task returns. A crash mid-task means redelivery and a second run (at-least-once), so the task **must be idempotent**.
- With `acks_late`, a child killed by a signal, OOM or `sys.exit()` is still acked (no redelivery). Add `task_reject_on_worker_lost=True` to redeliver. That can loop forever on a poison task that always OOMs.
- Redis/SQS `visibility_timeout` (Redis default 3600s, set in `broker_transport_options`): an unacked task gets redelivered to another worker once it passes, **while the first is still running**. It applies to `acks_late` tasks running longer than the timeout and to ETA/countdown/retry delays longer than the timeout (these can re-run in a loop).
  - Set the same value in `broker_transport_options`, `result_backend_transport_options` and `app.conf.visibility_timeout`. Apps sharing a broker get the shortest value.
  - Don't schedule hours-out countdowns through Redis. Use beat or an external scheduler.
- On a cold shutdown, unacked tasks stay invisible until the visibility timeout. Set `worker_soft_shutdown_timeout` above 0 to let them finish or re-queue.

## Idempotency patterns
- Pass IDs, not ORM objects or large payloads. Re-fetch inside the task, because queued objects go stale and overwrite newer edits.
- Guard side effects with a unique key: DB unique constraint or upsert, `SET key NX EX` in Redis, or a state column claimed with a conditional `UPDATE ... WHERE status='pending'` (check rowcount).
- External APIs: send an idempotency key derived from the task's business key, not from `self.request.id` (a new id on each re-publish).
- Django: publish only after commit, with `task.delay_on_commit()` (Celery 5.4+) or `transaction.on_commit(partial(task.delay, pk))`. Otherwise the worker can run before the row exists. In Django tests (`TestCase`) the transaction never commits, so on_commit tasks never fire unless captured (`captureOnCommitCallbacks`).

## Retries
- `self.retry(exc=e, countdown=...)` **raises** `Retry`. Code after it never runs. Call it as `raise self.retry(...)` for clarity.
- Defaults: `max_retries=3` (`None` means forever), `default_retry_delay=180`s.
- `autoretry_for=(httpx.TransportError,)` + `retry_backoff=True` (exponential 1, 2, 4... s) + `retry_backoff_max=600` (default) + `retry_jitter=True` (default). Never autoretry on bare `Exception`: it retries bugs.
- A retry is a new message, so the ETA rules above apply. A countdown longer than `visibility_timeout` on Redis causes duplicates.

## Serialization and security
- `task_serializer`, `result_serializer` default to `json`, and `accept_content` to `{'json'}`. Never add `pickle`: a pickle-accepting worker runs arbitrary code from anyone who can write to the broker.
- JSON args mean no `datetime`, `Decimal`, `UUID` or bytes surviving round-trip as-is. Pass ISO strings or ids.

## Results
- No result backend by default. If one is set, every task writes its state and return value. Set `task_ignore_result=True` globally and opt in per task.
- `result_expires` defaults to 1 day. Results pile up in Redis/DB if you lower it to never.
- Never `.get()` another task's result inside a task. It can deadlock when the pool is exhausted, and Celery blocks it by default (`disable_sync_subtasks`). Use `chain`/`chord`/callbacks.
- Chords need a result backend. On Redis 5.7+, allow `EVALSHA`, `SCRIPT LOAD`, `SISMEMBER`, `SADD` if commands are restricted.

## Time limits
- `task_time_limit` and `task_soft_time_limit` default to **no limit**. Set both, with soft < hard.
- Soft raises `SoftTimeLimitExceeded` in the task. Catch it to clean up. If you swallow it and return normally, failure handlers don't run.
- Hard kills the child process. `on_failure`/`task_failure` run in the parent (5.7).
- The gevent pool does not implement soft time limits, and it doesn't enforce the hard limit if the task blocks. Time limits don't work on platforms without SIGUSR1 (Windows). Prefer prefork when you rely on them.

## Concurrency and prefetch
- `worker_concurrency` defaults to the CPU count (5.7 also accepts `"auto"`). For I/O-bound tasks use more processes, or the gevent/eventlet pool. For CPU-bound tasks keep it at the core count.
- `worker_prefetch_multiplier` defaults to 4, so each process reserves 4 tasks. With long tasks this starves other workers. For long or uneven tasks use `worker_prefetch_multiplier=1` + `task_acks_late=True`. Short, latency-sensitive tasks can go much higher (64+).
- `worker_disable_prefetch` (Redis only) fetches a new task only when a slot is free, for tasks that can't be late-acked.
- Memory creep: Python keeps peak allocations. Recycle children with `worker_max_tasks_per_child` / `worker_max_memory_per_child`, but not too low.
- Separate queues for slow and fast tasks (`task_routes`) and dedicated workers per queue. One slow task type otherwise blocks everything.

## Redis broker ops
- Set `maxmemory-policy noeviction` on the broker Redis. Eviction silently drops queued tasks and bindings (`InconsistencyError ... _kombu.binding`).
- Use a dedicated Redis DB/instance, or `global_keyprefix`. `FLUSHDB`/`FLUSHALL` deletes queued and unacked tasks.
- Default RDB snapshots can lose recently queued tasks on a crash. Enable AOF for durability.
- Run exactly **one** beat scheduler per schedule. Two beats publish every periodic task twice.
