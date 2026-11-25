---
name: verify
description: Stack-detected one-shot verification - lint, format, types, tests, Django/Alembic migration checks, tsc/eslint, diff secret scan, diff review - as a PASS/FAIL table with real commands and exit codes. Use when the user says "/kit:verify", "verify this", "is it ready", "run all checks".
argument-hint: "[optional: base ref to diff against, default HEAD]"
disable-model-invocation: true
metadata:
  source: https://docs.djangoproject.com/en/5.2/ref/django-admin/
  also: https://alembic.sqlalchemy.org/en/latest/autogenerate.html https://docs.pytest.org/en/stable/reference/exit-codes.html https://docs.astral.sh/ruff/formatter/
  verified: 2026-11-25
---

# Verify

Base ref: $ARGUMENTS (empty = `HEAD`, i.e. uncommitted changes; use `origin/main` or similar for a branch).

## Rules
- Run every applicable check even after one fails; report them all. Run each command without a pipe, or with `set -o pipefail`, so the exit code is the tool's, not `tail`'s.
- Prefer the project's own entry points when they exist: `Makefile`/`justfile` targets (`check`, `lint`, `test`), pyproject task runners (`[tool.poe.tasks]`, hatch scripts), `package.json` scripts (`lint`, `typecheck`, `test`). Use the raw commands below only for gaps.
- `uv.lock` present: prefix Python tools with `uv run`. Node: use the lockfile's runner.
- Skip a row only when its tool or config is absent; mark it SKIP with the reason. Never mark PASS without having run it.
- No coverage percentage gate. Instead: every changed behavior needs a test in the diff or an existing test that exercises it. Name it, or mark the row FAIL.

## Checks
| Check | Command (when applicable) |
|---|---|
| Lint | `ruff check .` |
| Format | `ruff format --check .` |
| Types | `pyright` (or the configured `mypy`) |
| Tests, changed first | `pytest <tests for changed modules> -x -q`, then full `pytest -q`. Exit 5 = nothing collected = FAIL, not PASS |
| Django | `python manage.py check` and `python manage.py makemigrations --check` (implies `--dry-run`) |
| Alembic (`alembic.ini` present) | `alembic check` (1.9+; needs a reachable DB at `sqlalchemy.url`; same detection limits as autogenerate) |
| TS types | `npx tsc --noEmit` |
| JS lint | `npx eslint .` |
| JS tests | `npm test` |
| Secrets in diff | see below |
| Diff review | `git diff --stat <base>` then read the full diff |

## Secret scan (diff only)
Scan added lines of tracked changes, plus untracked files (`git ls-files --others --exclude-standard`):
`git diff <base> -U0 | grep -E '^\+' | grep -nE 'sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|xox[abprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|(api_key|secret|password|token)[[:space:]]*[:=][[:space:]]*.?[A-Za-z0-9_/+=.-]{12,}'`
Keep the two-stage form: one regex with a leading `^\+.*` exceeds ugrep's complexity limit (exit 2) where `grep` is aliased to ugrep. Final grep exit 1 (no match) (no match) = PASS; exit 0 = FAIL, list file and line with the value masked. Also FAIL on any added `.env`, `*.pem`, `*.key` file.

## Diff review (read it, don't just stat it)
Flag: debug leftovers (`print(`, `breakpoint()`, `console.log`, `pdb`), commented-out code, unrelated files, TODOs added without an issue, settings/secret changes, migrations that drop or rename columns, files over ~800 lines added.

## Output
```
| Check | Command | Exit | Result |
|---|---|---|---|
| Lint | uv run ruff check . | 0 | PASS |
...
Overall: READY / NOT READY
```
Then for each FAIL: the first relevant error lines and the fix (or `/kit:build-fix` for type/build errors). Then "Tests for changed behavior:" with test names. Report only; fix nothing unless asked.
