---
name: mysql
description: MySQL 8.x footguns for schema, indexes, queries, locking and online migrations - INSTANT/INPLACE limits, utf8mb4 collation, gap locks, deadlock retry, implicit casts, TIMESTAMP 2038. Use when "add a column to a big table", "slow MySQL query", "deadlock", "write a migration", "EXPLAIN this".
paths: ["**/migrations/*.py", "**/alembic/versions/*.py", "**/*.sql", "**/prisma/schema.prisma"]
metadata:
  source: https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html
  also: https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html https://dev.mysql.com/doc/refman/8.4/en/type-conversion.html https://docs.djangoproject.com/en/5.2/ref/databases/
  verified: 2026-11-25
---

# MySQL 8.x (InnoDB)

Check the server first: `SELECT VERSION();`. Several rules below are version-gated.
Large-table migration procedure: [migrations.md](migrations.md).

## Schema defaults
- `utf8mb4` only. `utf8` is a deprecated alias for `utf8mb3` (3 bytes, no emoji).
- Default collation `utf8mb4_0900_ai_ci` is case- AND accent-insensitive: a UNIQUE on `email` rejects `a@x.com` vs `A@x.com`, and `'resume' = 'résumé'`. Need case-sensitive: `utf8mb4_0900_as_cs` or `_bin` on that column.
- `_0900_` collations are `NO PAD`: trailing spaces are significant (`'a' != 'a '`). Older `utf8mb4_unicode_ci`/`utf8mb4_bin` are `PAD SPACE`. Keep one collation across joined columns.
- `TIMESTAMP` range ends `2038-01-19 03:14:07` UTC and converts through the session `time_zone`. Use `DATETIME(6)` storing UTC (range to 9999) for app timestamps; set the connection `time_zone='+00:00'`.
- Fractional seconds need an explicit precision, e.g. `DATETIME(6)` (max 6 digits).
- PK: `BIGINT UNSIGNED AUTO_INCREMENT` or a time-ordered UUID stored as `BINARY(16)`. Random UUIDv4 PKs fragment the clustered index; every secondary index carries a copy of the PK.
- Always declare an explicit PK. Adding one later rebuilds the table.
- Money: `DECIMAL(p,s)`, never `FLOAT`/`DOUBLE`.
- Keep `STRICT_TRANS_TABLES` in `sql_mode` (default). Without it, truncation and bad dates become silent warnings. Django recommends strict mode too.

## Indexes
- Leftmost prefix: an index on `(a,b,c)` serves `a`, `a,b`, `a,b,c`. It cannot serve `WHERE b=?` or `WHERE b=? AND c=?`.
- Order composite columns: equality columns first, then one range column. Columns after the first range column don't narrow the seek.
- Limits (DYNAMIC row format): 3072-byte key prefix, so with utf8mb4 (4 bytes/char) a full index fits `VARCHAR(768)` max. At most 16 columns per index.
- Index on `f(col)` is not used by `WHERE f(col)=?`, `WHERE col+1=?` or `DATE(created_at)=?`. Rewrite as a range, or add a functional index: `INDEX ((LOWER(email)))`. The double parens are required.
- To test dropping an index: `ALTER TABLE t ALTER INDEX i INVISIBLE`. It is instant and reversible, and the index is still maintained on writes. A PK cannot be invisible.
- An `ORDER BY` that doesn't match the index order gives `Using filesort`. Key parts accept `ASC`/`DESC` storage order (`INDEX (a, b DESC)`).

## Implicit conversions (silent full scans)
- `WHERE varchar_col = 123` compares as floating point and **cannot use the index**. It also matches `'123abc'` and `' 123'`. Always bind strings as strings.
- In comparisons, `'x6' = 0` is true. Never compare string columns to numeric literals.
- Joining columns of different charset/collation or type (INT vs VARCHAR) disables the index on one side.

## Queries
- `ONLY_FULL_GROUP_BY` is on by default. MySQL accepts a non-aggregated column only if it is functionally dependent on the GROUP BY (e.g. grouped by PK). Otherwise you get error 1055. `ANY_VALUE(col)` is nondeterministic.
- Upsert: `INSERT ... VALUES (...) AS new ON DUPLICATE KEY UPDATE c = new.c`. `VALUES(c)` in the UPDATE clause is deprecated. Affected rows: 1 = inserted, 2 = updated, 0 = unchanged. AUTO_INCREMENT is consumed even when it updates. Avoid it on tables with more than one UNIQUE key (it may update the wrong row).
- Pagination: keyset (`WHERE (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT n`). `OFFSET` scans and discards every skipped row.
- `max_execution_time` (ms, default 0 = off) applies to read-only `SELECT` only. Set a per-session or optimizer-hint cap for user-facing queries.

## EXPLAIN
- Read `type` best to worst: `const` > `eq_ref` > `ref` > `range` > `index` > `ALL`. `index` is a full index scan, not "good".
- `Extra`: `Using index` = covering index. `Using index condition` = ICP. `Using filesort` / `Using temporary` = review ORDER BY / GROUP BY.
- `EXPLAIN ANALYZE` **executes** the statement (SELECT, multi-table UPDATE/DELETE). Never run it on writes against prod data.

## Locking and transactions
- InnoDB default isolation is `REPEATABLE READ`. Locking reads, UPDATE and DELETE with a non-unique or range condition take next-key/gap locks over the **scanned** range. Concurrent INSERTs into that gap block, which is a common deadlock source. An UPDATE on an unindexed column locks every row scanned.
- `READ COMMITTED` disables gap locks (except FK and duplicate-key checks) and requires row-based binlog. **Django defaults MySQL to read committed** and warns that repeatable read can lose data. Plain SQLAlchemy/Prisma use the server default (RR).
- Deadlock = error 1213 (SQLSTATE 40001). InnoDB rolls back the victim's whole transaction, so retry the **whole transaction**, not the statement. Log every deadlock: `innodb_print_all_deadlocks=ON`. Last one: `SHOW ENGINE INNODB STATUS`.
- Lock wait timeout = error 1205 after `innodb_lock_wait_timeout` (default 50s). It rolls back **only the statement**, and the transaction stays open. Handle it by rolling back explicitly.
- Acquire row locks in a consistent order (e.g. sort IDs) and keep transactions short. Do no network calls inside a transaction.
- `SELECT ... FOR UPDATE SKIP LOCKED` is for queue-like claims only: it returns an inconsistent view. Use `NOWAIT` to fail fast (error 3572). Both are unsafe for statement-based replication.

## Connections
- The server closes idle connections after `wait_timeout`. Python pools: SQLAlchemy `pool_pre_ping=True` + `pool_recycle` below `wait_timeout`. Django: `CONN_MAX_AGE` + `CONN_HEALTH_CHECKS=True` (default False).
- Set `charset=utf8mb4` on the client connection too. A server-side default doesn't fix a client that negotiates `utf8mb3`.
