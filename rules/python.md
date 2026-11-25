---
paths: ["**/*.py", "**/*.pyi"]
---
# Python (kit)

Load the matching kit skill before you write or review code here. Its file globs only cover some of these files, so don't wait for it to auto-load:
- Any Python file: `kit:python-style`. Tests (`test_*.py`, `conftest.py`, factories): `kit:python-testing`. pyproject/ruff/pyright/uv config: `kit:python-tooling`.
- Django or DRF (views, urls, admin, tasks, anything importing `django`/`rest_framework`): `kit:django`. FastAPI, SQLAlchemy or Alembic: `kit:fastapi`. Airflow DAGs or Celery tasks: `kit:airflow-celery`. MCP servers: `kit:mcp-server-python`.

Hook interplay:
- The kit `ruff` hook formats and autofixes each edited `.py` file with the project's own ruff. Don't run `ruff format` yourself after an edit, and don't hand-format against it. Fix the errors it reports back.
- The commit-hygiene hook flags `print(`, `breakpoint()` and `pdb` outside tests. Diagnostics go through `logging`.

Environment:
- When the project has a `uv.lock`, run tools via `uv run ...` and add deps with `uv add` (`--dev` for tooling). Never `pip install` into the system or base interpreter, and never edit `uv.lock` by hand.
- After you edit a hook script or harness file, pipe a sample JSON payload into it and show the exit code and stdout.
