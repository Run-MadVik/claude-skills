# MySQL safe migrations (large or hot tables)

Sources: https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html,
https://dev.mysql.com/doc/refman/8.4/en/metadata-locking.html, https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html,
https://github.com/github/gh-ost/blob/master/doc/requirements-and-limitations.md, https://docs.percona.com/percona-toolkit/pt-online-schema-change.html,
https://docs.djangoproject.com/en/5.2/howto/writing-migrations/, https://www.prisma.io/docs/orm/prisma-migrate/workflows/customizing-migrations

## Rules that bite every migration tool (Django, Alembic, Prisma)
- **DDL is not transactional.** Each DDL implicitly commits before and after. A multi-step Alembic or Django migration that fails halfway leaves the earlier steps applied. Put one DDL per migration where possible, and write downgrade steps that tolerate partial state.
- **Metadata lock pileup.** `ALTER TABLE` waits for an exclusive MDL behind any open transaction that touched the table, even an idle `SELECT` in a transaction. New queries then queue behind the waiting ALTER and the app stalls. `lock_wait_timeout` defaults to 31536000s (1 year). Before DDL on a hot table, run `SET SESSION lock_wait_timeout = 5;` and retry on failure. Check `performance_schema.metadata_locks` and `information_schema.innodb_trx` for long transactions first.
- **Always pin the algorithm.** Write `ALGORITHM=INSTANT` (or `INPLACE, LOCK=NONE`) explicitly. MySQL then errors instead of silently falling back to a blocking copy. In Django use `RunSQL` (or `SeparateDatabaseAndState`), in Alembic `op.execute`.

## What is cheap
| Operation | Algorithm | Notes |
|---|---|---|
| ADD COLUMN (nullable or with default) | INSTANT | Default since 8.0.12. Any position only since 8.0.29 (before: last column only). |
| DROP COLUMN | INSTANT | 8.0.29+ |
| Each INSTANT add/drop | adds a row version | Max 64 row versions (`INFORMATION_SCHEMA.INNODB_TABLES.TOTAL_ROW_VERSIONS`). Then error 4092. A table rebuild resets it. |
| INSTANT not allowed | | `ROW_FORMAT=COMPRESSED`, tables with a `FULLTEXT` index, temp tables, or combined with a non-INSTANT action in one statement |
| ADD secondary INDEX | INPLACE, concurrent DML | No rebuild, but long on big tables. Replica lag equals the build time. |
| VARCHAR grow within the same length-byte class | INPLACE | Bytes = chars x 4 for utf8mb4. 0-255 bytes uses 1 length byte, 256+ uses 2. Crossing 255 to 256 bytes needs COPY, so utf8mb4 `VARCHAR(63)` to `VARCHAR(64)` is a copy. |
| Shrink VARCHAR, change column type, add STORED generated column, ENUM/SET change that alters storage size | **COPY** | Blocks writes. Use gh-ost/pt-osc. |
| ADD PRIMARY KEY | INPLACE but **rebuilds** | Expensive. Define PKs at create time. |

## When to use an online schema change tool
Use one for any COPY-only change, or any rebuild of a table too big to rebuild within your replica-lag budget.
- **gh-ost**: triggerless and binlog-based. Needs `binlog_format=ROW` with FULL row image. **Does not support foreign keys.** Throttles on replica lag.
- **pt-online-schema-change**: trigger-based. Needs a PK or UNIQUE index, and can't run on a table that already has triggers. Handles FKs via `--alter-foreign-keys-method` (`rebuild_constraints` preferred, `drop_swap` briefly drops the table).
- Managed MySQL (RDS/Aurora/Cloud SQL): check the provider's binlog and privilege settings before picking one.

## Expand-contract (zero-downtime rename, type change, NOT NULL)
1. **Expand**: add the new column (nullable, INSTANT). Deploy code that writes both old and new.
2. **Backfill** in PK-ranged batches (`WHERE id BETWEEN ? AND ?`, 1-10k rows, short transactions, sleep between). Never one giant `UPDATE`: it holds locks, bloats undo and lags replicas.
3. Switch reads to the new column. Verify with a count of mismatches equal to 0.
4. Enforce: add NOT NULL or a constraint (check the algorithm; NOT NULL rebuilds).
5. **Contract**: stop writing the old column, deploy, then drop it in a **later** release. Old app pods must never see a schema missing a column they SELECT.
- Never rename a column in one step while old code is running. Django `RenameField` does exactly that.
- Prisma: a field rename generates ADD + **DROP (data loss)**. Run `prisma migrate dev --create-only` and hand-edit it to `RENAME COLUMN`, or better, do expand-contract.
- Django: a migration adding a non-null field computes the default **once** for all existing rows. `default=uuid.uuid4` with `unique=True` fails. Use the documented 3-step pattern: add nullable, then RunPython backfill, then alter to unique/non-null. For big tables, run the backfill as batched code outside the migration transaction.
