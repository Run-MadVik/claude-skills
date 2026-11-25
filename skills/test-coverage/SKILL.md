---
name: test-coverage
description: Runs coverage, lists uncovered changed lines and branches, and writes missing behavior tests, each proven to fail when the behavior is broken. Use when the user says "/kit:test-coverage", "what's untested in my diff", "add missing tests", "coverage gaps".
argument-hint: "[optional: compare branch, default origin/main]"
disable-model-invocation: true
metadata:
  source: https://pytest-cov.readthedocs.io/en/latest/reporting.html
  also: https://github.com/Bachmann1234/diff_cover https://vitest.dev/guide/coverage
  verified: 2026-11-25
---

# Coverage gaps on changed code

Compare branch: $ARGUMENTS (empty = `origin/main`).

Goal is behavior tests for changed code, not a percentage. Python test rules: `/kit:python-testing`.

## 1. Measure (prefer the project's own coverage script if one exists)
- Python: `pytest --cov --cov-branch --cov-report=term-missing --cov-report=xml` (`uv run` prefix with `uv.lock`). Coverage config in pyproject (`[tool.coverage.run] source`, `branch = true`) wins over flags.
- Changed lines only, if `diff-cover` is installed: `diff-cover coverage.xml --compare-branch=<branch>`. Its default compare branch is `origin/main`; pass the real one if the default branch is `master`. Don't install it without asking.
- Without diff-cover: intersect `git diff -U0 <branch>` added line ranges with the `term-missing` output by hand.
- Node: `npx vitest run --coverage` (needs `@vitest/coverage-v8` or `-istanbul`) or `npx jest --coverage`.
Show the command and exit code. A test failure here: stop and report; don't measure coverage of a red suite.

## 2. List gaps
Table: `file:line-range` | what behavior it is (branch, error path, early return) | test to add. Skip: `if TYPE_CHECKING`, `__repr__`, abstract stubs, `if __name__ == "__main__"`, pure re-exports. Say what was skipped.

## 3. Write tests, one gap at a time
- Mirror the existing test layout, fixtures and factories (`factory_boy`, `conftest.py`) of the nearest test file.
- Assert the behavior (return value, raised error with `match=`, DB row, response status and body), not just that the line ran.
- Mock only I/O boundaries (HTTP, clock, LLM clients); never the function under test.

## 4. Prove each new test
For every new test: break the behavior it covers (invert the condition, return early, comment out the call), run the test, show it FAIL, restore the code, show it PASS. A test that still passes against broken code is deleted or rewritten. Never leave the sabotage in place: confirm `git diff` on the source file is back to the pre-test state.

## Report
Gaps found, tests added (name -> gap it covers -> fail-proof done yes/no), gaps left and why, before/after `diff-cover` or `term-missing` lines for the changed files.
