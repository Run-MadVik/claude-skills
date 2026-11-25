---
name: build-fix
description: Detects the build system, runs the build/type/check command, and delegates fixing to the kit:build-error-resolver subagent until green or 2 failed attempts per error. Use when the user says "/kit:build-fix", "fix the build", "pyright errors", "tsc is failing", "docker build broke".
argument-hint: "[optional: command to run, or path to scope]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  also: https://docs.djangoproject.com/en/5.2/ref/django-admin/
  verified: 2026-11-25
---

# Build fix loop

Scope / override command: $ARGUMENTS

## 1. Pick the command (first match wins; a user-given command beats all)
1. Project scripts: `Makefile` / `justfile` targets named `check`, `typecheck`, `lint`, `build`; `[tool.poe.tasks]` / `[tool.hatch.envs.*.scripts]` in pyproject; `package.json` `scripts.build` / `typecheck`.
2. Python with `uv.lock`: prefix with `uv run`. Without it, use the active venv; never `pip install` into the system interpreter.
   - Types: `pyright` (or `mypy` if that is what pyproject configures; don't run both unless both are configured).
   - Import/syntax smoke when no type checker is configured: `python -m compileall -q <src>`.
   - Django (`manage.py` present): `python manage.py check` and `python manage.py makemigrations --check` (implies `--dry-run`; non-zero exit = model changes without migrations).
3. Node: `npx tsc --noEmit` when `tsconfig.json` exists, else `npm run build`. Use the lockfile's runner (`pnpm`, `yarn`, `bun`, `npm`).
4. Docker: `docker compose build <service>` or `docker build .`. Only when the error is in the image build, not the app.

Run it, capture full output, and print the command plus exit code. Exit 0 on the first run: report green and stop.

## 2. Delegate
Spawn `kit:build-error-resolver` (Agent tool, subagent_type `kit:build-error-resolver`) with: the exact command, the error output (trimmed to the first error per file), and the rule "minimal diff, no refactors, no suppressions". If that agent type is unavailable, fix inline under the same rules.

## 3. Loop
- Re-run the same command after each fix batch. Show the error count before -> after.
- Fix root causes in dependency order: imports and missing modules, then types, then logic.
- 2 failed attempts on the same error: stop on that error, report what was tried and what it shows, and move to the next only if it is independent.
- Stop and ask instead of fixing when the fix needs: a new dependency, a lockfile change, a migration, an architectural change, or more errors appear than were fixed.

## Never
- `# type: ignore`, `# pyright: ignore`, `@ts-ignore`, `any`, `cast()` or loosened config to make errors vanish, unless the user approves each one.
- Deleting or skipping tests to make the build pass.

## Report
| Command | Before | After | Exit |
Then fixed (file:line, one line why), remaining (with the 2 attempts tried), anything that needs the user.
