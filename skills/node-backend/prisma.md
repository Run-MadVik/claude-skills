# Prisma footguns (6 and 7)

Sources: https://www.prisma.io/docs/orm/reference/prisma-client-reference (v7), /orm/prisma-client/queries/transactions, /orm/prisma-migrate/workflows/development-and-production, /orm/more/upgrade-guides/upgrading-versions/upgrading-to-prisma-7, connection-pool, special-fields-and-types, query-optimization-performance (fetched 2026-11-25).

Check the major version first. The Prisma docs site now shows the **Prisma 8** query API on some pages (`updateAll`/`updateAndCount`, `createAll`, `onConflict`). The `updateMany`/`createMany` names below are v6/v7. Don't mix the two.

## Prisma 7 upgrade (breaking)
- Needs Node 20.19+ and TypeScript 5.4+. It ships as ESM (`"type": "module"`, tsconfig `module: ESNext` + `moduleResolution: bundler`).
- Generator `provider = "prisma-client"` (`prisma-client-js` is deprecated). `output` is required, and the client no longer lands in `node_modules`, so fix the imports.
- A driver adapter is required: `new PrismaClient({ adapter: new PrismaPg(...) })` (`@prisma/adapter-pg`, `@prisma/adapter-mariadb` for MySQL/MariaDB, ...). `datasources`/`datasourceUrl` are gone.
- `prisma.config.ts` at the root holds the DB URL, schema path, migrations path and seed command. `url`/`directUrl`/`shadowDatabaseUrl` in `datasource` are deprecated.
- `.env` is **not** auto-loaded. Import `dotenv/config` in `prisma.config.ts` and at app entry.
- `migrate dev` and `db push` no longer run `prisma generate`, and `migrate dev`/`migrate reset` no longer seed. Run `prisma generate` and `prisma db seed` explicitly (CI too). `--skip-generate`/`--skip-seed` were removed.
- `prisma.$use()` middleware is removed. Use Client Extensions (`$extends`). The Metrics preview is removed.
- Pool defaults now come from the driver: `pg` defaults to `max` 10 and **no connection timeout** (`connectionTimeoutMillis: 0`). Set the timeout yourself. Invalid TLS certs are now rejected (`P1010`).
- No MongoDB support in 7.

## Return values
- `updateMany`/`deleteMany` return `{ count }`, never the rows. Re-query, or use `updateManyAndReturn`/`createManyAndReturn`. Those are **PostgreSQL, CockroachDB and SQLite only, not MySQL**.
- `deleteMany({})`, or `deleteMany()` with an undefined `where` variable, deletes every row. Assert the filter is non-empty.
- Use `count === 0` from `updateMany({ where: { id, version } })` for optimistic concurrency.
- `update`/`delete` on a missing row throws `P2025`. `findUnique` returns `null`. Map known codes (`P2002` unique, `P2025` not found, `P2003` FK) at the service boundary. Never send raw Prisma messages to clients.

## Transactions
- Interactive `$transaction(async (tx) => ...)` defaults: `maxWait` 2000 ms, `timeout` **5000 ms**. Past the timeout the transaction is rolled back and later `tx` calls fail. Set it per call, or globally with `new PrismaClient({ transactionOptions: { timeout, maxWait, isolationLevel } })`.
- Use only `tx` inside the callback. A call on the outer `prisma` client runs **outside** the transaction on another connection, and can deadlock against it.
- Keep HTTP calls, LLM calls and queue publishes out of the transaction. One transaction holds one connection, and `Promise.all` on `tx` runs serially anyway.
- The default isolation is the DB's own: MySQL `RepeatableRead`, Postgres `ReadCommitted`. Set `Prisma.TransactionIsolationLevel.Serializable` explicitly when you need it, and retry on `P2034` (write conflict/deadlock).
- The array form `$transaction([a, b])` takes no callbacks and can't branch on a prior result.

## Connections
- Each `PrismaClient` has its own pool. Create one per process. In dev with hot reload, cache it on `globalThis`. In Nest, create one `PrismaService` provider and call `$disconnect` in `onModuleDestroy`.
- v6 pool size defaults to `num_physical_cpus * 2 + 1` (URL `connection_limit`) with `pool_timeout` 10s. In v7 you set the pool on the adapter/driver instead.
- Serverless: every function instance has its own pool, which exhausts DB connections. Put an external pooler in front (PgBouncer, RDS Proxy) and keep the per-instance pool tiny. Run migrations over a direct (non-pooled) URL.
- Standalone Accelerate and `prisma+postgres://` URLs retire 2026-12-01. Don't pass Accelerate URLs to driver adapters.

## Migrations
- `migrate dev` is **development only**. It uses a shadow DB, detects drift, and can **prompt to reset (drop) the database** on drift or history conflicts. Never point it at shared, staging or prod.
- `migrate deploy` is for CI/prod. It applies pending migrations, never resets, and uses no shadow DB. It does **not** detect drift.
- `migrate reset` drops the DB. Dev only.
- Don't edit an applied migration file: deploy warns on modified migrations. Make a new one. Use `prisma migrate diff` to check drift.
- Adding a NOT NULL column to a populated table takes three steps: add it nullable, backfill, then make it required.

## Types and JSON
- `Decimal` fields come back as Decimal.js objects (`Prisma.Decimal`). Do math with `.plus()`/`.mul()`, never `Number()` for money. `JSON.stringify` turns them into strings. Document that in the API contract.
- `BigInt` fields come back as native `bigint`. `JSON.stringify` throws "Do not know how to serialize a BigInt". Use a replacer (`typeof v === 'bigint' ? v.toString() : v`) or map to a DTO. Watch `BigInt` autoincrement IDs.
- `Json` fields are typed loosely. Parse them with zod on read.

## N+1
- A loop of `findMany`/`findFirst` per parent is N+1. Use `include`/`select` on the parent query (2 queries) or a single `where: { id: { in: ids } }`.
- Prisma's dataloader batches `findUnique()` calls in the same tick (useful for GraphQL resolvers). It does **not** batch `findMany()`.
- `relationLoadStrategy: "join"` (one query) is Preview behind the `relationJoins` flag, on PostgreSQL, CockroachDB and MySQL.
- Prefer `select` over `include` on hot paths and wide tables. `include` fetches every scalar of the relation.
