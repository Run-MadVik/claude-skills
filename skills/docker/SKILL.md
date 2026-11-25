---
name: docker
description: Dockerfile and Compose footguns for Python (uv) and Node services - multi-stage, cache order, non-root, PID 1 signals, exec form, healthchecks, depends_on conditions, build secrets. Use when "write a Dockerfile", "dockerize this", "docker compose up fails", "container won't stop", "image too big".
paths: ["**/Dockerfile*", "**/*.Dockerfile", "**/compose*.y*ml", "**/docker-compose*.y*ml", "**/.dockerignore"]
metadata:
  source: https://docs.docker.com/reference/dockerfile/
  also: https://docs.astral.sh/uv/guides/integration/docker/ https://docs.docker.com/compose/how-tos/startup-order/ https://docs.docker.com/build/building/secrets/ https://github.com/nodejs/docker-node/blob/main/docs/BestPractices.md https://docs.docker.com/reference/compose-file/services/
  verified: 2026-11-25
---

# Docker and Compose

## Signals and PID 1 (why containers hang 10s on stop)
- Shell form `CMD python app.py` / `ENTRYPOINT npm start` runs under `/bin/sh -c`. Your process is not PID 1 and **gets no SIGTERM** from `docker stop`, so it is killed after the grace period. Always use exec form: `CMD ["python", "-m", "app"]`.
- A wrapper shell script must end with `exec "$@"` (or `exec gunicorn ...`) so the server replaces the shell.
- Node is not designed to run as PID 1: it ignores SIGINT/SIGTERM unless handled. Use `docker run --init`, `init: true` in Compose, or `tini`/`dumb-init` as ENTRYPOINT. Don't start with `npm start` either: npm swallows signals. Use `CMD ["node", "dist/main.js"]`.
- Python as PID 1 also needs a SIGTERM handler (uvicorn/gunicorn have one). Plain scripts: handle `signal.SIGTERM` or add `--init`.

## Layer cache order
- Copy lockfiles, install deps, **then** `COPY . .`. Any source change otherwise reinstalls every dependency.
- BuildKit cache mounts keep package caches out of layers: `RUN --mount=type=cache,target=/root/.cache/uv ...`, `--mount=type=cache,target=/root/.npm`.
- `apt-get update && apt-get install -y --no-install-recommends ... && rm -rf /var/lib/apt/lists/*` in **one** RUN. A separate `update` layer goes stale in the cache.
- `.dockerignore` at the context root (or `<name>.Dockerfile.dockerignore`, which wins): `.git`, `.venv`, `node_modules`, `__pycache__`, `.env*`, `dist`, test artifacts. A copied `.venv`/`node_modules` is built for the host platform and breaks in the image.

## Python with uv (from the uv Docker guide)
```dockerfile
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0 UV_NO_DEV=1
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-editable
COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-editable

FROM python:3.12-slim
RUN useradd --system --uid 10001 app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
USER app
CMD ["uvicorn", "pkg.main:app", "--host", "0.0.0.0", "--port", "8000"]
```
- `--no-install-project` gives a deps-only layer. `--no-editable` makes the venv independent of the source, so only `.venv` is copied to the runtime stage.
- `UV_LINK_MODE=copy` silences hardlink warnings when the cache mount is on a different filesystem. `UV_PYTHON_DOWNLOADS=0` forces the base image's Python, which must be **the same image** in both stages: the venv points at the interpreter path.
- Pin the uv image tag (`uv:0.13` or `uv:0.13.10`). Never use `:latest`.
- Add `.venv` to `.dockerignore`.

## Node
- `npm ci --omit=dev` (or `pnpm install --frozen-lockfile --prod`) in the final stage. Build in an earlier stage with dev deps, then copy `dist/` and prod `node_modules` only.
- Official node images ship a `node` user: `USER node`, plus `COPY --chown=node:node`.
- Prisma (`prisma-client-js`): run `prisma generate` in the build stage. The query engine must match the runtime OS + OpenSSL. Set `binaryTargets` (e.g. `debian-openssl-3.0.x`, `linux-musl-openssl-3.0.x`) when the build and runtime images differ.
- Set `NODE_ENV=production` at runtime.

## Non-root and hardening
- Create the user with a fixed UID, add `USER` before `CMD`, and `COPY --chown`. Files copied as root and owned by root are read-only to the app user. That breaks writable dirs like `/app/media`.
- Ports below 1024 need root. Listen on 8000/3000 instead.
- Compose for prod-like runs: `read_only: true` + `tmpfs: [/tmp]`, `cap_drop: [ALL]`, `security_opt: ["no-new-privileges:true"]`.
- Pin base images by tag + digest for reproducible builds. Prefer `python:3.12-slim` over alpine (musl) unless every wheel you need ships musllinux builds.

## Secrets
- Never use `ARG`/`ENV` for secrets. Build args are visible in `docker history` and provenance attestations, and ENV persists in the image.
- Build time: `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci`, built with `docker build --secret id=npmrc,src=$HOME/.npmrc`.
- Runtime with Compose: top-level `secrets:`. Each one is mounted as a file at `/run/secrets/<name>` (Linux containers only). The app reads the file, not an env var.
- A project-dir `.env` is auto-loaded by Compose for interpolation of `${VAR}` in the compose file. It is not injected into containers unless you use `env_file:`/`environment:`. Gitignore it.

## Compose startup and health
- `depends_on: [db]` waits only until the container is **running**, not ready. Use the long form:
  ```yaml
  depends_on:
    db: { condition: service_healthy, restart: true }
  ```
  Other conditions: `service_started`, `service_completed_successfully` (for one-shot migration jobs).
- A healthcheck must test real readiness, e.g. MySQL `["CMD", "mysqladmin", "ping", "-h", "127.0.0.1"]`, Redis `["CMD", "redis-cli", "ping"]`.
- Dockerfile `HEALTHCHECK` defaults: interval 30s, timeout 30s, start-period 0s, retries 3. `--start-interval` (default 5s) needs Engine 25.0+. Only the last `HEALTHCHECK` counts.
- The app still needs connection retry with backoff: dependencies restart independently in prod.
- Don't run migrations from every replica's entrypoint. Use a one-shot `migrate` service plus `service_completed_successfully`.

## Volumes
- Named volumes for DB data. Bind mounts only for dev source.
- Bind-mounting source over `/app` hides the image's `.venv`/`node_modules`. Add an anonymous volume (`- /app/node_modules`), or put the venv outside `/app` (`UV_PROJECT_ENVIRONMENT`).
- `docker compose down -v` deletes named volumes, which is your local DB.
