---
name: skill-builder
description: Creates or improves Claude Code skills (SKILL.md + supporting files) in the personal skills repo and installs them globally. Use when the user wants to make a new skill, turn a repeated prompt/checklist/procedure into a skill, or fix a skill that triggers wrong or is too long.
argument-hint: "[what the skill should do]"
metadata:
  source: https://code.claude.com/docs/en/skills.md
  verified: 2026-11-25
---

# Skill builder

Request: $ARGUMENTS

Skills repo = the kit plugin, loaded in place from `${CLAUDE_PLUGIN_ROOT}` (the git repo). Write new skills to `${CLAUDE_PLUGIN_ROOT}/skills/<skill-name>/`, never into `~/.claude/skills/`. They are invoked as `/kit:<skill-name>`. Agents go in `${CLAUDE_PLUGIN_ROOT}/agents/`, hooks in `${CLAUDE_PLUGIN_ROOT}/hooks/hooks.json`.

Existing skills: !`ls "${CLAUDE_PLUGIN_ROOT}/skills" || true`

For full frontmatter fields, substitutions and limits, read [reference.md](reference.md) before writing frontmatter beyond `name`/`description`.

## Steps

1. **Pin down the job.** From the request (ask only if truly ambiguous), get: what it does, when it should trigger, whether it has side effects, and what inputs it takes. If an existing skill already covers it, improve that one instead.
2. **Pick the type.**
   - *Reference* (conventions, domain knowledge): runs inline, no arguments needed. Use `user-invocable: false` if it is background knowledge, not an action.
   - *Task* (step-by-step actions): numbered steps. Use `disable-model-invocation: true` if it deploys, commits, sends messages, deletes, or costs money.
   - Large self-contained job that doesn't need chat history: add `context: fork` (with `agent: Explore` for read-only research).
3. **Name it.** Use lowercase-hyphenated, verb-ish names (`fix-issue`, `api-conventions`). Never use `synced`, `anthropic-skills`, `ship`, `ship-local`, or `steward`, and avoid shadowing a bundled command unless that's intended.
4. **Write the description.** It is the only thing Claude sees before invoking the skill, so it decides triggering.
   - Put what the skill does first, then "Use when …" with the concrete phrases and situations a user would actually say.
   - Third person, specific, under ~300 chars (hard listing cap is 1,536 including `when_to_use`).
   - Don't use `<` or `>`; write `[arg]` instead.
5. **Write the body.**
   - Write instructions, not narration: say what to do, not why. Every line costs tokens on every turn after the skill loads.
   - Put the most important rules at the top.
   - Keep SKILL.md under ~200 lines (500 max). Move detailed docs and examples to sibling `.md` files linked from SKILL.md, and put deterministic work in `scripts/` that the skill executes (referenced via `${CLAUDE_SKILL_DIR}/scripts/...`).
   - Use `$ARGUMENTS` / `$0` / `$name` for inputs and a `!` followed by a backtick-quoted command to inject live context (it must start a line or follow whitespace, and a non-zero exit aborts the skill, so append `|| true` if failure is OK). Never write a literal example of that syntax in a SKILL.md: it runs.
   - Pre-approve only the exact commands the skill needs in `allowed-tools` (e.g. `Bash(git status *)`), never broad `Bash`.
   - If a rule must *always* hold, tell the user it belongs in a hook, not a skill.
   - Add `metadata: {source: <doc URL>, verified: <YYYY-MM-DD>}` so stale facts are visible later.
   - Only include what Claude can't know: exact names, limits, version gates, footguns. Cut generic advice.
6. **Write files** to `${CLAUDE_PLUGIN_ROOT}/skills/<name>/`.
7. **Load:** no install step for a new skill in the kit plugin; tell the user to run `/reload-plugins`. Only a fresh machine needs `install.sh`.
8. **Self-review** before reporting:
   - `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint-skills.py" "${CLAUDE_PLUGIN_ROOT}/skills/<name>"` exits 0.
   - The frontmatter starts on line 1 and the YAML is valid. Quote values that contain `: `, `#`, or start with `[`.
   - Would the description trigger on 3 realistic user phrasings and stay quiet on 2 near-misses? Rewrite it if not.
   - The body has no filler, no duplicated reference material, and every linked file exists.
9. **Report:** give the path, the `/name` to invoke it, one example prompt that should auto-trigger it (if model-invocable), and anything skipped.

## Improving an existing skill

Read its files first. Typical fixes:
- **Doesn't trigger:** the description is missing the user's words. Add concrete phrases.
- **Triggers too often:** the description is too broad. Narrow it, or add `disable-model-invocation: true`.
- **Ignored mid-task:** the key rules are buried. Move them to the top, shorten the body, or use a hook.
- **Bloated:** move reference material to supporting files and replace prose with bullets.
