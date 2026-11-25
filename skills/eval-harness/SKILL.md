---
name: eval-harness
description: Eval-first development for agents and LLM features - capability vs regression suites, pass@k vs pass^k, code/model/human graders, LLM-judge calibration and bias, golden sets, CI. Use when "write evals for my agent", "is this prompt change better", "LLM as judge", "pass@k".
metadata:
  source: https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
  also: https://platform.claude.com/docs/en/test-and-evaluate/develop-tests.md https://arxiv.org/abs/2306.05685
  verified: 2026-11-25
---

# Eval harness

Write the eval before the change. If you can't write a check that fails today, you don't know what "better" means.

## Vocabulary
- **Task**: input plus success criteria. **Trial**: one run of a task. Agents are stochastic, so run several trials.
- **Transcript** (trace): the full record of a trial. On the Anthropic API that's the final `messages` array.
- **Outcome**: the final state of the environment. Grade the outcome, not the claim. "Booked your flight" in the transcript means nothing. The reservation row in the DB is the outcome.

## Two suites, different jobs
- **Capability** evals ("can it do X at all?") start at a low pass rate and give you a hill to climb. 100% means saturated: no more signal, so add harder tasks.
- **Regression** evals ("does it still do what it did?") should sit near 100%. Any drop blocks the change.
- Graduate capability tasks into the regression suite once they pass reliably.

## Metrics
- **pass@k**: at least one of k trials passes. It rises with k. Use it when one success is enough (a candidate generator with a verifier behind it).
- **pass^k**: all k trials pass. It falls with k: a 75% per-trial rate gives (0.75)^3 ≈ 42% pass^3. Use it for customer-facing agents where every run must work.
- At k=1 both equal the per-trial rate. At k=10 they tell opposite stories. Always state which one you report and the k.
- Track cost, latency, turns, and tool-call count alongside pass rate. A "better" prompt that doubles tokens may not be better.

## Building the set (golden set)
- Start with 20-50 tasks taken from real failures. Early changes have large effects, so small sets are enough. Grow the set as effects shrink.
- Test a task by asking: would two domain experts reach the same pass/fail verdict on their own? If not, the task is ambiguous and adds noise.
- Everything the grader checks must be stated in the task (file path, output format, threshold semantics). Otherwise you penalize correct agents.
- Write a reference solution for each task that passes all graders. It proves the task is solvable and the grader is wired correctly.
- A 0% pass@100 on a frontier model usually means a broken task or grader, not an incapable agent.
- Balance it: include cases where the behavior should NOT happen (should not search, should not call the tool, should refuse). One-sided sets produce over-triggering.
- Keep a held-out split you never tune against. Overfitting to the visible set is the default failure.

## Graders
| Grader | Use for | Watch out |
|---|---|---|
| Code (tests, DB state, schema/regex, diff vs reference) | anything machine-checkable | brittle exact match (`96.12` vs `96.124991`); use tolerances |
| Model (LLM-as-judge with rubric) | tone, faithfulness, instruction following, tool-use quality | must be calibrated against humans |
| Human | calibrating judges, subjective or high-risk outputs | slow; sample, don't grade everything |

- Prefer code graders. Prefer many automatically graded tasks over a few hand-graded ones.
- Grade what was produced, not the exact path taken. Asserting an exact tool-call sequence punishes valid novel solutions. Add transcript checks only for real constraints ("< 10 turns", "never called `delete_*`").
- Give multi-step tasks partial credit (identified issue, verified user, issued refund) so progress is visible.

## LLM-as-judge
- Use a different model from the one that generated the output. Judges show self-enhancement bias, plus position and verbosity bias.
- For pairwise A/B, judge both orders and count only agreeing verdicts. Don't let length correlate with the score: state in the rubric that length is not a criterion.
- Use one isolated judge call per rubric dimension, not one call scoring everything.
- Constrain the output (`correct`/`incorrect`, or 1-5 with anchored descriptions). Turn thinking on so the judge reasons before scoring.
- Give it an out: allow `Unknown` when evidence is insufficient, so it doesn't guess.
- Calibrate: hand-label a sample of outputs and measure judge-human agreement before trusting the judge in a gate. Re-check after changing the judge prompt or model.
- Only ever put a judge with measured agreement in a release gate. Flaky graders in CI train people to ignore red.

## Environment hygiene
- Start every trial from a clean environment: fresh DB, tmp dir, container, git checkout. Shared state causes correlated failures and inflates scores. Claude has been seen reading git history left by earlier trials.
- Pin the model ID, temperature, tools, and system prompt per run. Record them with the results.
- Read transcripts. Every failure should look fair: either the agent erred or the grader is wrong. Don't trust a score until someone has read a sample of transcripts.

## In CI
- Run regression evals on every change to prompts, tools, model ID, or harness code. Run capability evals nightly or on demand (they're costly).
- Gate on regression pass^k with a fixed k and seed set. Report capability deltas against the base branch, not absolute numbers.
- Cache by (task, model, prompt hash) so unchanged pairs don't re-run. Cap total spend per CI run.
- Store each run as JSONL (`task_id, trial, model, prompt_hash, pass, score, cost, latency, transcript_path`) so you can diff runs.

## Related
- Tool design that evals will exercise: `/kit:agent-harness-construction`. Using an eval as a loop's done condition: `/kit:loop-design-check`.
- Python test rules for the grader code itself: `python-testing`.
