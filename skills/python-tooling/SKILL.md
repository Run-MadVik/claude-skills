---
name: python-tooling
description: Sets up or fixes a Python project's toolchain - uv, ruff (Google-strict config), pyright, pytest, coverage, pre-commit, plus security scans and packaging. Use when the user says "set up ruff", "add linting to this Python project", "configure pyright", "pyproject setup", "prepare to publish to PyPI".
disable-model-invocation: true
argument-hint: "[project-dir]"
metadata:
  source: https://docs.astral.sh/ruff/formatter/
  also: https://docs.astral.sh/ruff/settings/ https://docs.astral.sh/uv/reference/settings/ https://github.com/astral-sh/ruff-pre-commit
  verified: 2026-11-25
---

# Python tooling

Target: `$ARGUMENTS` (default: current dir).

## Rules that bite
- Use uv only: `uv add`, `uv add --dev`, `uv sync`, `uv run <tool>`. No pip, venv, conda or `requirements.txt`. Dependencies go in `pyproject.toml`.
- Ruff takes `target-version` from `[project].requires-python`. Setting both makes `target-version` win silently, so set only `requires-python`. Inference is skipped when a config is passed with `--config`.
- `ruff format` doesn't sort imports. Run `ruff check --select I --fix` first, then `ruff format`.
- These conflict with the formatter: W191, E111, E114, E117, D206, D300, Q000-Q004, COM812, COM819, ISC002. So do non-default isort `force-single-line`, `force-wrap-aliases`, `lines-after-imports`, `lines-between-types` and `split-on-trailing-comma`. Ruff warns when one is on. Keep them off and ignore the rules.
- Selecting a preview rule (e.g. PLW1514) without `preview = true` is ignored with a warning.
- Library deps use `>=` lower bounds and are never pinned exactly. Pin dev tools that gate CI (ruff, pyright), or a new release can turn CI red overnight.
- `lint` targets are read-only (`ruff check`, `ruff format --check`). `--fix` belongs only in the format target and pre-commit. CI and local runs use the same paths.
- pyright: use `typeCheckingMode = "strict"` for new code and `"standard"` for an existing untyped codebase. Never spread blanket ignores to get strict passing.
- `filterwarnings = ["error"]` turns third-party DeprecationWarnings into failures. Scope ignores with `"ignore::DeprecationWarning:pkgname"`, never drop the setting.

## Steps
1. Read the existing `pyproject.toml`, `ruff.toml`/`.ruff.toml`, `setup.cfg`, `.flake8`, `mypy.ini`, `pyrightconfig.json` and `.pre-commit-config.yaml`. If ruff config lives in `ruff.toml`, edit that, because `[tool.ruff]` in pyproject is ignored when `ruff.toml` exists.
2. Merge [pyproject.toml](pyproject.toml) into the project. Keep the user's existing values, and show the diff of any value you change. Add `requires-python` if it's missing (ask which version).
3. Replace black, isort and flake8 with ruff, and mypy with pyright, only after the user confirms. Remove their config sections in the same change.
4. Copy [.pre-commit-config.yaml](.pre-commit-config.yaml), keeping `rev` equal to the pinned ruff version. Run `uvx pre-commit install`.
5. Run `uv sync`, then `uv run ruff check --select I --fix . && uv run ruff format . && uv run ruff check . && uv run pyright && uv run pytest`. Report the counts. On an existing codebase, don't mass-fix in the same change as the config: ask first.
6. If the user asked for them, also do [security.md](security.md) and [packaging.md](packaging.md).
