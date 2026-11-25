---
name: loop-design-check
description: Designs or reviews an autonomous agent loop - machine-decidable done conditions, Goodhart-proof verifiers, spinning detection, turn/budget/recursion stops. Use when "design an agent loop", "will this loop run away", "agent keeps retrying", "set max turns", "review my loop".
metadata:
  source: https://code.claude.com/docs/en/agent-sdk/agent-loop.md
  also: https://code.claude.com/docs/en/cli-reference.md https://docs.langchain.com/oss/python/langgraph/graph-api.md https://docs.langchain.com/oss/python/langgraph/graph-api-control-flow.md https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls.md
  verified: 2026-11-25
---

# Loop design check

A loop grinds toward whatever its check measures. If the check is wrong, the loop delivers the wrong thing faster. The goal, the verifier and the stops are the design. The rest is plumbing.

## Gate: should this be a loop at all?
Build a loop only if all four hold. Otherwise do the task once, by hand.
1. The task repeats, or it takes more than one iterate-and-check cycle.
2. Verification can be automated (command, query, diff vs reference).
3. The budget can absorb N iterations at the worst case.
4. The agent has tools that run the thing and see the real result, not just edit files.

## 1. Done condition (machine-decidable)
- One command, exit 0 or not. "Make it good" or "improve quality" cannot terminate. Test it by asking: could someone outside the domain run one command and say done or not done?
- Write the **boundary** next to the done condition (what must NOT change). Without it the loop cheats:
  - Done: `pytest -q` exits 0. Boundary: no test file deleted or skipped, no assertion removed, coverage not lower, `git diff --stat tests/` reviewed.
- Prefer reconciliation to self-assertion: a diff against a golden file or upstream total, or a row count that matches the source. Agent-written tests can be weakened. External facts can't.
- Layer it: hard gate (tests, typecheck, lint), then a reconciliation check, then optional judge-graded quality (`/kit:eval-harness`).
- Settle every clarification before launch. An unattended loop won't stop to ask. It runs a guess to the end.

## 2. Verifier (anti-Goodhart)
- The verifier is independent of the builder: a separate process, CI job, or subagent with no write tools. Never let the agent that wrote the code declare it done.
- The builder cannot edit the verifier, the acceptance tests, or their config. Enforce this with a deny rule or hook on those paths, not a sentence in the prompt.
- Gaming patterns to check the diff for: deleted or `skip`ped tests, `assert True`, broadened `except`, mocked-out unit under test, hardcoded expected outputs, `# type: ignore` / `noqa` spam, lowered thresholds in config.
- Exit codes are final. If the check exits 1, the iteration failed whatever the agent says.

## 3. Stops (every loop needs all three)
| Stop | Claude Code / Agent SDK | LangGraph | Raw Messages API |
|---|---|---|---|
| Iteration cap | `--max-turns` (print mode) / `max_turns`. No limit by default | `recursion_limit` (top-level config key, not under `configurable`) | your own counter on `tool_use` rounds |
| Spend cap | `--max-budget-usd` / `max_budget_usd`. No limit by default | your own token or cost accounting | sum `usage` per response |
| Wall clock | `timeout` around the process | `asyncio.wait_for` / run timeout | same |

- Agent SDK `max_turns` counts each tool-call turn **plus one** for the final text answer. Too low a value ends in `error_max_turns` with no `result`.
- The budget cap is checked after each response, so spend can overshoot by one response plus running subagents. Leave headroom.
- Always branch on `ResultMessage.subtype` (`success`, `error_max_turns`, `error_max_budget_usd`, `error_during_execution`, `error_max_structured_output_retries`). Only `success` has `result`. Iterate the stream to the end rather than breaking at the result.
- LangGraph's default recursion limit is about 10,000 super-steps (10,000 in 1.0.6-1.1.3, 10,007 from 1.1.4), so it is not a budget. Set it explicitly per run. Use the Python `RemainingSteps` managed value to route to a graceful finish before `GraphRecursionError`.
- For Claude Code `/goal` and Stop-hook loops, see `use-goal` and `automate-hooks` (Stop hooks must honor `stop_hook_active`).

## 4. Spinning detection
Trip a breaker and escalate, rather than letting the model retry, when:
- The same tool and the same arguments repeat 3 or more times in a row, or the same error string repeats across iterations.
- The verifier's failure set hasn't shrunk in N iterations (track failing test IDs, not just pass/fail).
- The diff oscillates (a change applied, reverted, reapplied). Hash the working tree each iteration.
- Context is growing with no new files touched (rereading, replanning).
- There are retries after `is_error` on the same tool with no change in input. Cap per-tool retries in the loop.

On a trip: stop, write a failure capture (`/kit:agent-debugging`), and hand off to a human. Don't hand off to a bigger model by default.

## 5. Loop type
- **Servo** (run until done): has a done condition. Stops on success or a cap. Fits `/goal`, `claude -p` with caps, or a LangGraph cycle with a conditional exit.
- **Regulator** (keep a state): no endpoint. It runs on a schedule, acts only on change, and leaves things alone inside a dead band. Fits `/loop` or `/schedule`.
- **Plan/build/judge**: the planner writes the spec plus decidable acceptance, the builder implements, an independent judge runs acceptance, and failures go back with reasons. Three failed rounds, then escalate. For multi-agent fan-out, see `orchestrate-workflows`.

## 6. Red lines
- The loop opens PRs and proposes changes. A human merges, deploys, pays, or flips "done".
- A self-modifying loop (one that rewrites its own prompts, rules, or verifier) needs a stricter review gate before each change takes effect, not a looser one.
- Run it by hand once before automating. Cron comes last.

## Review checklist (any hit = send it back)
1. Done condition not decidable by a single command.
2. Builder and verifier are the same agent, or the builder can edit the verifier.
3. Done condition has no boundary (tests can be deleted or weakened).
4. Relies on the agent asking a question mid-run.
5. Missing any of: iteration cap, spend cap, wall-clock cap.
6. No spinning breaker, so it can retry the same failure forever.
7. Non-idempotent side effects inside the loop body (re-runs duplicate writes).
8. Stale CLAUDE.md, memory, or docs that the loop depends on, with no owner.
