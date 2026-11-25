---
name: orchestrate-workflows
description: Plans and runs Claude Code dynamic workflows (JS scripts that fan out many subagents) - when to use one vs subagents/agent teams, ultracode, script patterns, cost, resume, /workflows. Use when the user says "use a workflow", "ultracode", "fan out agents", "orchestrate subagents", or plans a codebase-wide sweep, big migration, or cross-checked research.
metadata:
  source: https://code.claude.com/docs/en/workflows.md
  verified: 2026-11-25
---

# Orchestrate agents with workflows

## Rules (top priority)
- **Run only on explicit opt-in:** the `ultracode` keyword, ultracode mode on, the user's own words ("use a workflow", "fan out agents"), a skill/command that says to, or a named saved workflow. Otherwise describe the workflow, estimate agents/cost, and ask. Tell them `ultracode` skips the ask next time.
- **Load `/workflow-authoring` before writing any script.** It holds the full script API; don't guess option names.
- **Pilot first:** run one directory / one narrow question, check per-agent tokens in `/workflows`, then scale.
- **Respect the size guideline** (`workflowSizeGuideline`: small under 5, medium under 10 (default; small on Pro), large under 50 agents). It is advice, not a cap; exceed it only when the user asks.
- **Pre-approve the tools agents need** (allow rules) before a long run, or it stalls on permission prompts.
- No mid-run user input. Need sign-off between stages? Use separate workflows.

## Pick the tool
| Need | Use |
|---|---|
| 1-3 delegated tasks, you decide turn by turn | Subagent (Agent tool) |
| Repeatable instructions | Skill |
| A few long-running peers with a shared task list | Agent team |
| Dozens-hundreds of agents, script decides, resumable | **Workflow** |

Good fits: codebase-wide bug sweep, 500-file migration, research cross-checked by voting, plan drafted from several angles then weighed, adversarial review.
Bad fits: anything a handful of tool calls can do, or anything that needs the user to choose between stages.

## Starting one
- Prompt keyword: `ultracode: audit every endpoint under src/routes/ for missing auth`. Only fires in human-typed prompts (not `-p`, scheduled tasks, webhooks). Escape it with backticks.
- Session-wide: `/effort ultracode` (off: `/effort ultracode off`); `claude --effort ultracode`. Removes the large-run warning and subagent concurrency limit, so it burns tokens faster.
- Bundled: `/deep-research [question]` (needs WebSearch).
- Saved: `/[name]`, plugin: `/plugin:name`. Input reaches the script as the `args` global (`undefined` if none).

## Script shape
```js
export const meta = { name: 'audit-routes', description: 'Audit routes for auth gaps',
  phases: [{ title: 'Audit' }, { title: 'Verify' }] }   // pure literal, first statement
const files = args?.files ?? []
const audits = await pipeline(files,
  f => agent(`Audit ${f} for missing auth. Return findings.`, { label: f, phase: 'Audit', schema: FINDINGS }),
  r => r && agent(`Adversarially verify: ${JSON.stringify(r)}`, { phase: 'Verify', schema: VERDICT }))
return audits.filter(Boolean)          // agent() returns null on stop/fatal error
```
- `parallel(tasks)`: run all at once, wait for all. `pipeline(items, ...stages)`: each item flows through stages independently (no waiting on the slowest). Prefer `pipeline` for multi-stage work.
- `schema` makes agents return validated JSON; keep results in script variables so only the final answer enters context.
- `phase(title)` / `log(msg)` group and annotate progress. `phases` titles in `meta` must match exactly.
- `stallMs` per agent for long tasks (e.g. `1800000`).
- Forbidden in the script: `Date.now()`, `Math.random()`, `new Date()` (pass via `args`), `import()`, filesystem/shell. Agents do all real work.

## Design patterns
- **Find then verify:** cheap finder agents, then a skeptical verifier per finding; keep only confirmed.
- **Multi-angle + judge:** N agents draft independently, one agent compares and picks/merges.
- **Vote:** several agents answer the same claim; keep majority/consensus.
- **Shard:** split the file list into batches, one agent per batch, to stay under the 1,000-agent and 4,096-item limits.
- Give every agent prompt full context: it sees nothing but the prompt. Same model/tools/schema across a fan-out shares the prompt cache.

## Watching, stopping, resuming
- `/workflows`: `Enter` drill in, `f` filter, `p` pause/resume, `x` stop agent/run, `r` restart agent, `s` save script (project `.claude/workflows/` or personal `~/.claude/workflows/`).
- Relaunching the same script replays completed agents from cache in start order. The first changed or failed agent **and every agent started after it** rerun, so don't edit or reorder early stages before a relaunch.
- Runs don't continue after leaving the session: `claude --resume`, then ask to relaunch. `nothing to resume` = start a new run.
- Usage limit hit: interactive subscription runs pause and resume at reset (max 2 waits); else relaunch after reset.

Limits, env vars, settings, stall errors, headless permissions: [reference.md](reference.md).
