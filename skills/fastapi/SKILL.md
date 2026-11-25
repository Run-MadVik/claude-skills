---
name: fastapi
description: FastAPI + Pydantic v2 + async SQLAlchemy 2.0 + Alembic footguns - event-loop blocking, lifespan, yield deps, AsyncSession and lazy loads, Alembic autogenerate gaps, CORS, httpx tests. Use when writing or reviewing FastAPI code, "add an endpoint", "MissingGreenlet", "alembic missed my change".
paths: ["**/alembic/env.py", "**/alembic/versions/*.py", "**/routers/*.py", "**/dependencies.py", "**/deps.py"]
metadata:
  source: https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/
  also: https://fastapi.tiangolo.com/async/ https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html https://alembic.sqlalchemy.org/en/latest/autogenerate.html https://docs.pydantic.dev/latest/migration/ https://fastapi.tiangolo.com/release-notes/
  verified: 2026-11-25
---

# FastAPI + async SQLAlchemy

Stack assumed: FastAPI 0.16x (Python 3.11+, Pydantic v2 only), SQLAlchemy 2.0 asyncio, Alembic, MySQL via `asyncmy`/`aiomysql`.
Testing, Alembic and Pydantic detail: [reference.md](reference.md).

## def vs async def
- `async def` endpoints and deps run **on the event loop**. A single blocking call (`requests`, `time.sleep`, sync DB driver, `open()` on a slow disk, CPU-heavy work) stalls every request in that worker.
- Plain `def` endpoints and deps run in a threadpool, which is safe for blocking I/O but has limited threads. Choose per function: async libs mean `async def`, blocking libs mean `def`. Never mix blocking calls into `async def`.
- Plain helper functions you call yourself are **not** moved to a threadpool. Only endpoints and dependencies are. From async code, offload blocking work with `await starlette.concurrency.run_in_threadpool(fn, *args)` or `await anyio.to_thread.run_sync(fn, *args)`.
- Create HTTP clients (`httpx.AsyncClient`) once in lifespan and reuse them; set explicit timeouts.

## Lifespan, not on_event
- Use `FastAPI(lifespan=...)` with an `@asynccontextmanager`. `@app.on_event` is deprecated. **If `lifespan` is set, `startup`/`shutdown` handlers are not called at all.**
- Lifespan runs only for the main app, **not** for mounted sub-apps (`app.mount(...)`).
- Call `await engine.dispose()` after the `yield` in lifespan. Don't run `Base.metadata.create_all` at startup in real apps; Alembic owns the schema.

## Dependencies with yield
- Since 0.118, code after `yield` runs **after the response is sent** (0.106-0.117 ran it before). A `commit()` after `yield` can fail while the client already got `200`. **Commit inside the endpoint/service**, and use the dep only for session open/close/rollback.
- `Depends(dep, scope="function")` (0.121+) closes the dep after the endpoint returns, before the response is sent. A `scope="request"` (default) dep can't depend on a `scope="function"` one.
- In a yield dep, `except` must re-raise (or raise an `HTTPException`). Since 0.110 FastAPI requires the re-raise, so swallowing the exception hides the real error.
- `StreamingResponse` with a session from a yield dep: the session stays open until streaming ends (0.118+). Keep the stream short or load the data before streaming.
- Deps are cached per request by default: the same `Depends(get_db)` in two sub-deps gives one session. Opt out with `Depends(dep, use_cache=False)`.

## AsyncSession
- One `AsyncSession` per request (yield dep) and **one per concurrent task**. Never share a session across `asyncio.gather()` branches or background tasks.
- `async_sessionmaker(engine, expire_on_commit=False)`. Otherwise every attribute access after `commit()` triggers a refresh, which under asyncio is implicit IO and raises `MissingGreenlet`.
- `MissingGreenlet` almost always means a **lazy load**. That's common when Pydantic serializes an ORM object's relationship in the response. Fix it with an eager load in the query: `selectinload()` for collections, `joinedload()` for many-to-one.
- Set `lazy="raise"` on relationships (or use `AsyncAttrs` + `await obj.awaitable_attrs.rel`) so a missing eager load fails in tests, not prod. `await session.refresh(obj, ["rel"])` loads one relationship explicitly.
- Avoid `cascade="all"`: it includes `refresh-expire`. List cascades explicitly (e.g. `"save-update, merge, delete"`).
- **MySQL has no RETURNING:** server-generated values (`server_default=func.now()`, DB-side defaults) aren't on the object after `flush()` under asyncio. Use `__mapper_args__ = {"eager_defaults": True}` or `refresh()`.
- MySQL closes idle connections after 8h (`wait_timeout`): `create_async_engine(url, pool_pre_ping=True, pool_recycle=3600)`.
- Use 2.0 style only: `await session.execute(select(...))`, `.scalars()`, `await session.get(...)`. No `session.query()`.

## Responses and Pydantic
- `response_model` (or the return annotation) **filters** output to the declared fields. Return a separate `UserOut` model, never the ORM/`UserIn` with `password`. If both are given, `response_model` wins. Use `response_model=None` to disable it.
- Use `model_dump(exclude_unset=True)` for PATCH so omitted fields aren't overwritten with defaults.
- Since 0.151, JSON `null` and an omitted value are different: `null` on a non-nullable field is a 422 even when a default exists. Clients wanting the default must omit the key.
- Since 0.148, defaults of omitted Query/Header/Cookie/Form params and model fields are **not validated** unless `validate_default=True`.
- Since 0.132, JSON bodies require a JSON `Content-Type` by default. Opt out with `strict_content_type=False` for legacy clients.
- 0.155 removed the arbitrary `**extra` kwargs on `Query()`/`Path()`/`Body()`/etc. (now a `TypeError`). Use `json_schema_extra={...}`.
- Pydantic v2 `Optional[X]` without `= None` is **required** (and nullable). Extra input keys are silently ignored by default (`extra="ignore"`). Use `ConfigDict(extra="forbid")` on request models.

## BackgroundTasks
- `BackgroundTasks` run in the same process after the response is sent. They're lost on crash or redeploy, with no retry and no visibility. Use them only for small fire-and-forget work (an email ping). Anything that must happen goes to a real queue (Celery/arq) after the DB commit.
- Don't pass the request's session or ORM objects into a task. Pass ids and open a fresh session inside the task.

## Security
- `allow_credentials=True` forbids `["*"]` for `allow_origins`, `allow_methods` and `allow_headers`. List them explicitly. Wildcard origins never carry cookies or `Authorization`.
- `OAuth2PasswordBearer` only extracts the bearer token. Validation is yours: `jwt.decode(token, key, algorithms=[ALGORITHM])`, always with an explicit `algorithms` list. The current tutorial uses **PyJWT** (not python-jose) and **pwdlib + Argon2** (not passlib).
- Login: verify a dummy hash when the user doesn't exist, so response timing doesn't reveal which usernames are valid.
- Scopes: declare with `Security(dep, scopes=[...])` and read the required set in the dep via a `SecurityScopes` param.
- `root_path=` on `FastAPI()` is deprecated (0.146). Use `fastapi run --root-path /api` or the server's flag behind a proxy.
