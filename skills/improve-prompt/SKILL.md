---
name: improve-prompt
description: Rewrites a prompt for Claude Code using the official prompt-library patterns (outcome, self-check, reference, target, artifact, format). Manual only - run /improve-prompt with the prompt when you say "improve my prompt", "how should I phrase this", "rewrite this prompt".
disable-model-invocation: true
argument-hint: "[prompt to improve]"
metadata:
  source: https://code.claude.com/docs/en/prompt-library.md
  verified: 2026-11-25
---

# Improve prompt

Don't run the task. Return only the rewritten prompt in a code block, then one line per pattern you added. If `$ARGUMENTS` is empty, ask for the prompt. If it's already strong, say so and stop.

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
