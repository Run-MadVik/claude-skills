---
name: redis
description: Redis correctness footguns - cache stampede and TTL jitter, SET NX PX locks and Redlock limits, eviction policy, big keys, MULTI vs Lua, pub/sub loss, streams, cluster hash tags. Use when "add a Redis cache", "distributed lock", "rate limit with Redis", "Redis queue", "Redis memory full".
metadata:
  source: https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/
  also: https://redis.io/docs/latest/develop/reference/eviction/ https://redis.io/docs/latest/develop/using-commands/transactions/ https://redis.io/docs/latest/develop/programmability/eval-intro/ https://redis.io/docs/latest/develop/pubsub/ https://redis.io/docs/latest/develop/data-types/streams/ https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html
  verified: 2026-11-25
---

# Redis

Check the server version first (`INFO server`, `redis_version`). Several commands below are version-gated.

## Caching
- **Stampede.** When a hot key expires, N workers recompute it at once. Pick one fix:
  - Single-flight: the miss path takes a short lock (`SET lock:k tok NX PX 5000`). Losers serve stale data or poll briefly.
  - Early refresh: store `{value, soft_expiry}` with a longer real TTL, and refresh in the background once past the soft expiry.
- **TTL jitter.** Keys written together expire together. Use `ttl = base + random(0, base*0.1)`.
- Invalidate by **delete after DB commit**, not by writing the new value: concurrent writers race. Use `transaction.on_commit` in Django.
- Cache misses for nonexistent rows too (short TTL sentinel). Otherwise you get penetration on every request for a bad ID.
- Plain `SET k v` **clears any existing TTL**. Pass `KEEPTTL` (6.0+) when updating a value but keeping its expiry.
- Hash field TTLs (`HEXPIRE`, 7.4+) let one hash hold per-field expiry. Before 7.4, a TTL is per key only.

## Locks
- Acquire: `SET lock:res <random token> NX PX <ttl>`. The token must be unique per acquisition.
- Release: compare-and-delete only. Never plain `DEL`, which can release another client's lock after yours expired. On 8.4+ use `DELEX key IFEQ token`. Earlier, use the Lua script `if redis.call("get",KEYS[1])==ARGV[1] then return redis.call("del",KEYS[1]) else return 0 end`.
- A lock expires while you work (GC pause, slow I/O). **Mutual exclusion holds only within the TTL.** For correctness-critical writes, use a **fencing token** (monotonic `INCR` checked by the resource/DB), or use a DB row lock instead.
- A single-primary lock is unsafe across failover: replication is async, so a promoted replica may not have the key.
- Redlock (N=5 independent primaries, majority within validity time) still assumes bounded clock drift. Redis TTLs use wall clock, not a monotonic clock. Redis's own docs say to implement fencing tokens. Don't reach for Redlock to get "safety". Use it only for efficiency locks.
- Retry acquisition after a **random** delay. Cap lock extensions.

## Atomicity: MULTI vs Lua
- `MULTI/EXEC` **does not roll back.** A runtime error (e.g. WRONGTYPE) fails that one command while the rest still run. Only queue-time (syntax) errors abort the whole EXEC.
- `WATCH` + `MULTI` = optimistic CAS. EXEC returns null if a watched key changed (including by expiry or eviction). Retry in a loop. On 8.4+, `SET ... IFEQ` / `DELEX ... IFEQ` give single-command CAS for strings.
- Lua (`EVAL`/`EVALSHA`) is atomic and blocks the **whole server** while it runs, so keep scripts short. Pass **every key in `KEYS[]`**, never build key names inside the script (it breaks Cluster). `SCRIPT KILL` only works if the script hasn't written yet. The script cache is volatile: handle `NOSCRIPT` by reloading. Client libs' `register_script` does this.
- Rate limiting: use a sliding window in one Lua script (ZSET of timestamps), or `INCR` + `EXPIRE` set only when INCR returns 1. Two separate round trips are not atomic.

## Memory and eviction
- `maxmemory` default is 0 (no limit) on 64-bit. `maxmemory-policy` default is `noeviction`: writes **error** once full.
- Pure cache: `allkeys-lru` (good default) or `allkeys-lfu`. `volatile-*` policies evict only keys with a TTL, and act like `noeviction` if none have one.
- Don't mix a cache and durable data (sessions, queues, locks) under an `allkeys-*` policy: locks and stream entries get evicted. Use separate instances, or `volatile-*` with TTLs only on cache keys.
- With replication or AOF, leave headroom below RAM: replica and AOF buffers aren't counted toward `maxmemory`.
- Big keys block the event loop on `DEL`, `HGETALL`, `SMEMBERS`, `LRANGE 0 -1`. Use `UNLINK` (async free) and `HSCAN`/`SSCAN`/`ZSCAN`. Find them with `redis-cli --bigkeys` / `--memkeys` (SCAN-based, safe-ish on prod).
- Never call `KEYS pattern` in app code. Use `SCAN` with `MATCH`/`COUNT` and accept duplicates in the results.

## Key design
- `app:entity:id[:field]`, e.g. `shop:user:42:cart`. Keep keys short but readable. Version the prefix (`v2:`) to invalidate a whole shape on deploy.
- Every non-durable key gets a TTL. Audit with `SCAN` + `TTL` (-1 = no expiry).
- **Cluster:** multi-key commands, MULTI and Lua need all keys in one hash slot (16384 slots). Co-locate with a hash tag: `{user:42}:cart` and `{user:42}:profile`. Don't hash-tag everything into one slot (hot shard). Cluster has only DB 0, so don't use `SELECT`.

## Messaging
- **Pub/Sub is at-most-once.** A disconnected or slow subscriber loses messages forever, and there is no replay. Never use it for jobs or anything that must arrive. In Cluster use sharded `SPUBLISH`/`SSUBSCRIBE` (7.0+).
- **Streams + consumer groups** give at-least-once delivery, so handlers must be idempotent:
  - `XREADGROUP GROUP g c COUNT n BLOCK ms STREAMS s >` reads new entries. Read with ID `0` on startup to reprocess **your own** pending entries first.
  - Entries stay in the PEL until `XACK`. A crashed consumer's entries are stuck until another consumer claims them: `XAUTOCLAIM s g c <min-idle-ms> 0-0 COUNT n` (6.2+).
  - Dead-letter: check the delivery count in `XPENDING`. Past a threshold, `XADD` the entry to a DLQ stream and ACK it. Redis has no built-in DLQ.
  - Cap length: `XADD s MAXLEN ~ 100000 * ...`. The `~` makes trimming approximate and cheap. Without a cap the stream grows forever.
- Celery on Redis: its docs say configure Redis not to evict keys (`noeviction`). Eviction loses bindings and tasks (`InconsistencyError ... _kombu.binding`). An unacked task is redelivered after `visibility_timeout` (default 1h), so ETA/countdown longer than that runs twice: raise it via `broker_transport_options`.

## Clients and pooling
- One pool per process, created at startup. Never create a client per request.
- After `fork` (gunicorn preload, Celery prefork), don't share sockets: create the pool post-fork.
- Python asyncio: `redis.asyncio`. Close it on shutdown (`await r.aclose()`). Set `socket_timeout` and `socket_connect_timeout` explicitly, because defaults differ across redis-py releases.
- Node: `ioredis` or `node-redis`. Always attach `.on("error", ...)`: an EventEmitter `error` with no listener throws and kills the process.
- Pipeline independent commands to cut round trips. A pipeline is **not** atomic.
