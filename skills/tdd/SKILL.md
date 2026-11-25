---
name: tdd
description: Strict red-green-refactor via the kit:tdd-guide subagent - failing test output must be shown before any implementation. Use when the user says "/kit:tdd", "do this TDD", "test first", "write the failing test first".
argument-hint: "[behavior to implement or bug to fix]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  also: https://docs.pytest.org/en/stable/reference/exit-codes.html
  verified: 2026-11-25
---

# TDD: red, green, refactor

Behavior: $ARGUMENTS

Delegate to `kit:tdd-guide` (Agent tool, subagent_type `kit:tdd-guide`) with the behavior, the test runner command, and the rules below. If that agent type is unavailable, run the cycle inline under the same rules. Python test rules: `/kit:python-testing`.

## Per behavior (one at a time, smallest first)
1. **Red**: write one test for one behavior. Run only it. Show the command and the failing output.
   - It must fail on an assertion about the behavior (or the missing name/attribute), not on a syntax error, a broken fixture or an import of an unrelated module.
   - pytest exit 5 means no tests were collected: the test is not running, fix that first.
   - A test that passes before implementation proves nothing: tighten it or drop it.
2. **Green**: the minimum production change that makes it pass. Re-run it, show it passing, then run the module's other tests.
3. **Refactor** (optional): only with all tests green; re-run after. No new behavior in this step.

## Bug fixes
The red test reproduces the reported bug. After the fix, prove it: revert the fix (`git stash push -- <file>`), run the test, show it fails, restore (`git stash pop`), show it passes.

## Never
- Write implementation before showing red output in this session.
- Edit a test's assertion to match the implementation's output without saying why the original expectation was wrong.
- Mock the unit under test. Mock only I/O boundaries (network, clock, filesystem, subprocess, LLM/API clients).

## Report
Per cycle: test name, red output line, green output line. Then the full-suite command and its result.
