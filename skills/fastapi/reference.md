# FastAPI reference: testing, Alembic, Pydantic v2

## Testing
- In async tests, use `httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test")` with `@pytest.mark.anyio` (or pytest-asyncio). `TestClient` can't be used inside `async def` tests.
- `ASGITransport` **does not run lifespan**. Anything set up in lifespan (clients, pools, `app.state`) is missing. Wrap the app in `asgi_lifespan.LifespanManager(app)`, or use a sync `with TestClient(app):` block, which does run it.
- `app.dependency_overrides[get_db] = override`. The key must be the **exact function object** used in `Depends(...)`. Overriding a wrapper or a re-imported copy silently does nothing. Reset with `app.dependency_overrides = {}` in fixture teardown.
- An override for a yield dep should itself `yield` the test session. To roll back per test, open a connection, `begin()`, bind the session with `join_transaction_mode="create_savepoint"`, and roll back the outer transaction in teardown.
- `sqlite+aiosqlite:///:memory:` gives each pooled connection its own empty DB. It hides MySQL behavior (RETURNING, collation, locking), so prefer a MySQL test container. If you do use SQLite, pass `poolclass=StaticPool`.
- `RuntimeError: Task attached to a different loop` comes from creating a loop-bound object (engine, client) at import time or in a fixture with a different loop scope. Create it inside an async fixture with a matching scope.
- Assert on response bodies too, not only status codes. `response_model` filtering bugs (leaked fields) only show up in the JSON.

## Alembic
- Async projects: `alembic init -t async migrations`. `env.py` uses `async_engine_from_config` + `await connection.run_sync(do_run_migrations)` under `asyncio.run(...)`.
- `target_metadata = Base.metadata` and **import every model module** in `env.py` (or in the package that defines `Base`). Unimported models are invisible to autogenerate, and their tables show up as "removed".
- Autogenerate **cannot** detect:
  - table or column **renames**: they come out as drop + add, which loses data. Hand-edit them to `op.alter_column(..., new_column_name=...)` / `op.rename_table`.
  - anonymously named constraints
  - `Enum` changes on backends without native ENUM
- Server-default changes are compared only with `compare_server_default=True`. Named CHECK constraint detection is opt-in and off by default since 1.19.2. Column type changes are compared by default (`compare_type`).
- Set `MetaData(naming_convention={...})` on `Base` before the first migration, so constraints get stable names that autogenerate and downgrades can target.
- Always read the generated file before committing it. Autogenerate is a draft, not a diff you can trust.
- CI gate: `alembic check` (1.9+) exits non-zero if models have changes not yet in a revision.
- **MySQL has no transactional DDL**, so a revision that fails midway stays half-applied. Keep revisions small, split data migrations (`op.execute` / batch updates) from schema changes, and write real `downgrade()` bodies.
- `alembic upgrade head --sql` renders offline SQL for DBA review of big-table ALTERs.

## Pydantic v2 (v1 names that still appear in generated code)
| v1 | v2 |
|---|---|
| `class Config: orm_mode = True` | `model_config = ConfigDict(from_attributes=True)` |
| `.dict()` / `.json()` | `.model_dump()` / `.model_dump_json()` |
| `parse_obj` / `from_orm` | `model_validate(obj)` (with `from_attributes=True` for ORM objects) |
| `parse_raw` | `model_validate_json` |
| `.copy(update=...)` | `.model_copy(update=...)` |
| `__fields__` / `update_forward_refs()` | `model_fields` / `model_rebuild()` |
| `@validator` / `@root_validator` | `@field_validator` (+ `@classmethod`) / `@model_validator(mode=...)` |
| `allow_mutation=False` | `frozen=True` |
| `BaseSettings` from `pydantic` | `pydantic_settings.BaseSettings` + `SettingsConfigDict` |

- `@model_validator(mode="after")` receives the model **instance**, not a dict.
- `@field_validator` has no `each_item`. To validate list elements, annotate the item: `list[Annotated[str, Field(pattern=...)]]`. A `Field(pattern=...)` on the list itself no longer pushes down to the items.
- Number to `str` coercion is off by default: `int` input to a `str` field is a validation error.
- `model_dump_json()` output is compact and can differ from `json.dumps(model.model_dump())`.
- FastAPI 0.128+ dropped `pydantic.v1` support entirely; the minimum is Pydantic 2.7.
