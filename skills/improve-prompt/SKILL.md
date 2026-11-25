---
name: improve-prompt
description: Suggests a sharper rewrite of the user's prompt to Claude Code using the official prompt-library patterns (outcome, self-check, reference, target, artifact, format). Use when a prompt is vague or missing a check, or the user says "improve my prompt", "how should I phrase this", "rewrite this prompt".
argument-hint: "[prompt to improve]"
---

# Improve prompt

## Modes

- **With arguments** (`$ARGUMENTS` non-empty): don't run the task. Return only the rewritten prompt in a code block, then one line per pattern you added. If it's already strong, say so and stop.
- **Auto-triggered on a vague prompt:** do the task anyway if intent is clear (ask only if truly ambiguous). End the reply with one line:
  `Sharper next time: "<rewritten prompt>"` — only when the rewrite adds at least one missing pattern. Never lecture; never suggest on already-specific prompts.

## Patterns to check (in order)

1. **Outcome, not steps** — what done looks like; let Claude find the files.
   `add rate limiting to the public API and make sure existing tests still pass`
2. **A way to check its own work** — run / test / compare / verify in the same prompt (or `/verify` against the running app).
   `write the migration, run it against the dev database, and confirm the schema matches`
3. **A reference to match** — an existing file, test, or pattern.
   `add a settings page that follows the same layout as the profile page`
4. **A measurable target** — metric + threshold for perf/coverage work.
   `get the bundle size under 200KB and show me what you removed`
5. **The artifact itself** — paste the error/log/screenshot or `@file`, not a description of it.
   `why is the build failing? @build.log`
6. **Answer format** — format, length, or audience.
   `explain how the payment retry logic works as an HTML page with a diagram`

## Rewrite rules

- Keep the user's words and intent; add only the missing patterns, using real names from the current repo/session (files, tests, commands) instead of placeholders.
- One sentence or two, not a spec. Drop patterns that don't apply (no metric for a rename).
- Large or risky change → suggest plan mode first.
- Same prompt used repeatedly → suggest saving it as a skill; repeated context → CLAUDE.md.
