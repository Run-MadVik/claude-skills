---
name: django
description: Django 5.2 + DRF 3.16 on MySQL footguns: ORM bulk ops, locking, transactions, DRF permissions/serializers, MySQL migrations, deploy settings, pytest-django. Use when writing or reviewing Django/DRF code, "add a migration", "N+1 in this view", "why is my signal not firing", "is this safe to deploy".
paths: ["**/models.py", "**/models/*.py", "**/migrations/*.py", "**/serializers.py", "**/settings.py", "**/settings/*.py"]
metadata:
  source: https://docs.djangoproject.com/en/5.2/ref/models/querysets/
  also: https://docs.djangoproject.com/en/5.2/ref/databases/ https://www.django-rest-framework.org/api-guide/permissions/ https://pytest-django.readthedocs.io/en/latest/helpers.html
  verified: 2026-11-25
---

# Django + DRF on MySQL

Stack assumed: Django 5.2 LTS, DRF 3.16, MySQL 8 (InnoDB), pytest-django, factory_boy.
DRF detail, testing and verify commands: [reference.md](reference.md).

## ORM: what skips your code
- `QuerySet.update()`, `bulk_create()`, `bulk_update()` never call `save()` and never send `pre_save`/`post_save`. Logic in `save()` or signals silently doesn't run.
- `QuerySet.delete()` doesn't call `Model.delete()`, but does send `pre_delete`/`post_delete` per object.
- `auto_now` is only set by `Model.save()`. Not by `update()`, and not by `save(update_fields=[...])` unless that field is in the list.
- `full_clean()` is never called by `save()`. DRF `ModelSerializer` doesn't call it either. Model `clean()` and validators only run via forms/admin.
- **MySQL:** `bulk_create()` does not set `pk` on the returned objects (only PostgreSQL, MariaDB, SQLite 3.35+ do). Re-query by a unique key if you need ids.
- **MySQL:** `bulk_create(ignore_conflicts=True)` turns non-duplicate errors (invalid values, NOT NULL violations) into warnings, even in strict mode. Rows vanish silently.
- `bulk_create` doesn't work for multi-table inheritance children or M2M.

## ORM: queries
- `select_related` = SQL JOIN, for FK/OneToOne (forward) only. `prefetch_related` = second query, for M2M and reverse FK. Use `Prefetch("x", queryset=..., to_attr=...)` to filter the prefetched set.
- Chaining `.filter()` on a prefetched relation (`obj.toppings.filter(...)`) ignores the prefetch cache and hits the DB per row.
- `iterator()` ignores `prefetch_related` unless `chunk_size` is passed.
- **MySQL:** has no streaming; `iterator()` still loads the whole result set into driver memory. Batch large scans by pk ranges.
- DRF never optimizes querysets. Every nested serializer or `source="rel.field"` is an N+1 unless the view's `get_queryset()` adds `select_related`/`prefetch_related`.
- `len(qs)` / `if qs:` evaluate the whole queryset. Use `.count()` / `.exists()` unless you'll iterate it anyway.

## Races and locking
- Counter updates: `.update(n=F("n") + 1)`. A `F()` assigned on an instance stays on it and re-applies on every later `save()`: call `refresh_from_db()` after.
- `select_for_update()` must run inside `transaction.atomic()`; in autocommit it raises `TransactionManagementError` when evaluated (the lock is taken at evaluation, not at call).
- **MySQL:** `select_for_update()` filtered on non-indexed columns locks the **whole table** for the transaction. Filter on unique/indexed fields.
- **MySQL:** supports `nowait`, `skip_locked`, `of`; `no_key=True` raises `NotSupportedError`.
- `select_for_update()` can't lock the nullable side of an outer join (`select_related` on a nullable FK): `NotSupportedError`. Use `of=("self",)`.
- **MySQL:** `update()` filtered across related tables may run SELECT then UPDATE (no self-select updates), which is racy. Wrap in `atomic()` + lock, or filter on local columns.
- `get_or_create`/`update_or_create` are only race-safe if the lookup fields have a DB unique constraint.
- Keep Django's default MySQL `isolation_level` of `read committed`. MySQL's own default `repeatable read` can make `get_or_create()` raise `IntegrityError` and then the `get()` still finds nothing.

## Transactions
- Don't `try/except` a DB error *inside* `atomic()`. Wrap the risky statement in its own nested `atomic()` and catch outside it, or the outer block is broken.
- Side effects (Celery task, email, webhook) go in `transaction.on_commit(fn)`. Otherwise a worker can read rows before the commit, or act on a rolled-back write. Use `functools.partial` for args, since callbacks get none.
- `on_commit(..., robust=True)` keeps later callbacks running if one raises. With the default `robust=False`, one exception skips the rest.
- `ATOMIC_REQUESTS=True` wraps each view; opt a view out with `@transaction.non_atomic_requests`. Streaming responses run outside it.

## MySQL schema and migrations
- **No transactional DDL on MySQL.** A migration that fails halfway leaves earlier operations applied, and you have to fix it by hand. `atomic = False` changes nothing on MySQL. Keep each migration small: one schema change, or one data change.
- Put data migrations (`RunPython`) in their own migration, separate from schema changes. Use `apps.get_model("app", "Model")`, never a direct model import, since the live model is newer than the migration state.
- Always pass `reverse_code` (`migrations.RunPython.noop` if nothing needs undoing). Without it, the migration is irreversible and blocks `migrate app 00NN` rollbacks.
- Adding a unique non-null field to a populated table: add it nullable, backfill in a `RunPython`, then alter it to unique + non-null (3 migrations). A single-step default puts the same value on every row.
- Large-table ALTER: MySQL 8 reduces table rebuilds but can still take locks. Read the SQL with `sqlmigrate`. For big tables, run the DDL with an online tool (gh-ost / pt-online-schema-change) and use `SeparateDatabaseAndState` so Django's migration state stays in sync.
- Column drop: deploy code that stops reading it first, then drop in a later release.
- `unique=True` on `CharField` with utf8mb4 may be capped at `max_length=255`. A `TextField` can't be `unique` ("BLOB/TEXT column used in key specification").
- The default `utf8mb4_0900_ai_ci` collation is case-insensitive: `"Fred" == "freD"`, and unique rejects both. Set `db_collation="utf8mb4_0900_as_cs"` where case matters.
- Keep `sql_mode` strict (`STRICT_TRANS_TABLES`, the MySQL default) or truncation is silent. Create the DB with `CHARACTER SET utf8mb4`.
- Legacy `TIMESTAMP` columns + `USE_TZ=True` corrupt values. Existing `DATETIME` columns aren't upgraded to `DATETIME(6)` automatically.
- Squash with `squashmigrations app 00NN`. Delete the old files only after every environment has migrated past them, and give `RunPython` ops `elidable=True` if they can be dropped.

## Settings and security
- `manage.py check --deploy` against the **production** settings module. It catches DEBUG, SECRET_KEY, HSTS, secure cookies.
- `SECURE_PROXY_SSL_HEADER` only behind a proxy you control that strips/sets the header. Otherwise clients can spoof HTTPS.
- `CSRF_TRUSTED_ORIGINS` entries need a scheme: `"https://app.example.com"`, wildcard `"https://*.example.com"`.
- DRF `SessionAuthentication` enforces CSRF only for **authenticated** requests. A login view must apply CSRF itself.
- DRF default `DEFAULT_PERMISSION_CLASSES` is `AllowAny`. Set `IsAuthenticated` globally and open up per view.
- DRF throttling is not a security control. It uses non-atomic cache ops, and `X-Forwarded-For` is spoofable unless `NUM_PROXIES` is set.
- Raw SQL: `cursor.execute(sql, params)` / `.raw(sql, params)`, never f-strings. `extra()` and `RawSQL` take params too.
- `CONN_MAX_AGE` > 0 with MySQL: also set `CONN_HEALTH_CHECKS=True`. MySQL closes idle connections after `wait_timeout`.

## Async
- The ORM is async-unsafe. Calling it (even indirectly from a sync helper) in an event-loop thread raises `SynchronousOnlyOperation`. Use the `a`-prefixed methods (`aget`, `acreate`, `async for`) or `sync_to_async`.
- **Transactions don't work in async mode.** Put `atomic()` blocks in a sync function and call it with `sync_to_async`.
- Async views under WSGI get a one-off event loop and no concurrency benefit. Any sync middleware forces a thread per request even under ASGI.
- Disable `CONN_MAX_AGE` (persistent connections) in async mode.
