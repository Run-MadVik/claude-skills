---
name: python-testing
description: Pytest conventions and anti-false-green rules for Python tests - layout, raises/match, no-mock-under-test, time/DST, async, network isolation, regression proof. Use when writing or fixing Python tests, "add tests for this", "why does this test pass when it shouldn't", "flaky pytest".
paths: ["**/test_*.py", "**/*_test.py", "**/conftest.py"]
metadata:
  source: https://github.com/wdm0006/python-skills/tree/main/skills/python/testing-strategy
  also: https://github.com/honnibal/claude-skills https://google.github.io/styleguide/pyguide.html https://docs.python.org/3/library/unittest.mock.html https://docs.pytest.org/en/stable/how-to/mark.html
  verified: 2026-11-25
---

# Python testing (pytest)

## Anti-false-green (highest priority)
- A new regression test must fail without the fix. Revert the fix (or `git stash` it), run the test, see it fail, then restore. Report that you did this.
- Never mock the function under test or its module's internals. Mock only I/O boundaries: network, clock, filesystem, subprocess, randomness.
- An assertion inside `if` or `for` can pass vacuously. Assert the precondition first (`assert items`, `assert len(rows) == 3`).
- Assert full values (`assert result == [...]`), not just `len()`, truthiness or `in`.
- Use `pytest.raises(ValueError, match=r"...")` and always pass `match`. A bare `raises(Exception)` passes on any bug.
- A known bug gets `@pytest.mark.xfail(strict=True, reason=...)`, so it fails loudly once fixed. Never skip it silently.
- `assert_not_called()` can pass when production code swallows the error. Patch with `Mock(side_effect=AssertionError("must not load"))` instead.
- Don't weaken or delete an assertion to make a test pass. Fix the code, or ask.

## Layout and naming
- `tests/test_<module>.py` mirrors `src/<pkg>/<module>.py`. Shared fixtures go in `tests/conftest.py`. Use pytest only, never `unittest.TestCase` in new code.
- Name tests `test_<unit>_<condition>_<expected>`, e.g. `test_parse_empty_input_raises`.
- Use `@pytest.mark.parametrize` with `ids=` instead of copy-pasted tests or a loop inside one test.
- Use `tmp_path` for files, `monkeypatch.setenv`/`setattr` for env and globals, and `capsys`/`caplog` for output. Never touch real `$HOME`, CWD or env without them.
- Fixture scope defaults to `function`. Widen it only for read-only expensive resources.
- Config lives in `pyproject.toml` (`/python-tooling`): `--import-mode=importlib` tests the installed package, `--disable-socket` (pytest-socket) makes unmocked network calls fail, and `xfail_strict = true` is set.

## Time, randomness, ordering
- Freeze the clock (`time-machine` or inject a `now` callable). Never assert against a real `datetime.now()`.
- Pin the timezone. Test a DST transition day (e.g. `2025-03-09`, `America/New_York`) and the midnight boundary for any date logic. Use aware datetimes (ruff DTZ).
- Inject a seeded `random.Random(0)` or `np.random.default_rng(0)`. Never seed the global RNG.
- Compare unordered output as sets, or `sorted()` it first. Serialize with `sort_keys=True` for golden files.

## Async
- Use `pytest-asyncio` (or `anyio`) markers. Wrap every await that could hang in `asyncio.wait_for(..., timeout=1)`.
- Yield with `await asyncio.sleep(0)`, not real sleeps. In `finally`, release gates and `await` or cancel spawned tasks.

## Property tests (Hypothesis)
- For parsers, serializers and invariants, add `@given` tests. Round-trip properties (`loads(dumps(x)) == x`) catch the most bugs.
- Keep strategies in `tests/strategies.py`. Build constraints into the strategy rather than using `assume()` or `.filter()`.
- Register domain types with `st.register_type_strategy`.

## Mocking traps
- Patch where the name is **looked up**, not where it's defined. If `app/svc.py` does `from requests import get`, patch `app.svc.get`, not `requests.get`. Patching the wrong one leaves the real call in place, so the test silently hits the network.
- Use `patch(..., autospec=True)` (or `create_autospec`) so a mock rejects wrong signatures and nonexistent methods. A bare `MagicMock` accepts any call, and the test stays green after an API rename.
- `patch()` substitutes an `AsyncMock` for an `async def` target automatically. A hand-built `Mock()`/`MagicMock()` passed as `new=` for something that's awaited isn't awaitable. Use `AsyncMock(return_value=...)`.
- Set `strict_markers = true` (or `--strict-markers`) and register every mark. Otherwise a typo like `@pytest.mark.slwo` only warns, and `-m slow` silently skips the test.
- Framework specifics: `/kit:django` (django_db, on_commit, query counts, factory_boy) and `/kit:fastapi` (ASGITransport, lifespan, dependency_overrides).

## Coverage
- `uv run pytest --cov --cov-report=term-missing`. Branch coverage is on. The gate is `fail_under = 85`.
- Coverage proves that lines ran, not that behavior was checked. The rules above matter more than the number.
