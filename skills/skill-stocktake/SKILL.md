---
name: skill-stocktake
description: Audits a skills directory for overlapping skills, stale metadata.verified dates, descriptions that over- or under-trigger, and bloated SKILL.md files; report only. Use when the user says "/kit:skill-stocktake", "audit my skills", "which skills overlap", "are my skills stale".
argument-hint: "[optional: skills dir, default the kit plugin's skills]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/skills.md
  verified: 2026-11-25
---

# Skill stocktake (report only)

Target: $ARGUMENTS

## Resolve the target
1. Argument given: use it.
2. Else `${CLAUDE_PLUGIN_ROOT}/skills`. If that path appears here with the variable unexpanded (the skill is not running as a plugin skill), or does not exist, use `./skills`, then `.claude/skills`.
3. Print the resolved path and the number of skill folders found.

## Mechanical pass
Linter: `${CLAUDE_PLUGIN_ROOT}/scripts/lint-skills.py` if it exists, else `scripts/lint-skills.py` in the cwd. Run `python3 -I <linter> <target>` and keep its output verbatim. It covers frontmatter keys, name/folder match, description length, broken links, home paths, dynamic-context commands without `|| true`, and `metadata.verified` older than 90 days.
No linter: check those by hand for each `SKILL.md`, and say the linter was missing.

## Judgment pass (read every SKILL.md frontmatter, bodies only where needed)
- **Overlap**: two skills whose descriptions share trigger phrases or whose bodies cover the same procedure. Name both and which one should own it. Also flag overlap with installed plugins the user named as already covering an area (claude-mem plan/do/handoff, tokensave exploration, context7 docs, ponytail and `/simplify`, built-in `/code-review`, `/security-review`).
- **Stale**: `metadata.verified` over 90 days, or missing; `metadata.source` missing or not an official doc URL.
- **Over-triggering**: model-invocable description that is generic ("Python best practices", "helps with code") or says it applies to every task; no `paths:` on a skill that is only relevant to some file types.
- **Under-triggering**: description with no "Use when" phrases a user would actually type; key trigger words only in the body.
- **Wrong invocation mode**: a skill with side effects (commits, deploys, writes outside the repo) lacking `disable-model-invocation: true`; a reference skill that sets it and so never auto-loads.
- **Bloat**: SKILL.md over 200 lines, or generic advice Claude already knows, or long code samples; detail that belongs in a sibling reference file.

## Output
```
| Skill | Lines | Verified | Issues |
|---|---|---|---|
```
Then findings by priority: `[high|medium|low] skill - issue - suggested change`. High = broken (won't load, wrong trigger, unsafe auto-invocation). Change nothing; offer `/kit:skill-builder` for the fixes the user picks.
