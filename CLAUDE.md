# Claude Skills repo

Personal Claude Code skills. Each `skills/<name>/` is symlinked into `~/.claude/skills/` by `./install.sh`.

## Commands
- Lint all: `python3 scripts/lint-skills.py skills`
- Lint one: `python3 scripts/lint-skills.py skills/<name>`
- Install / relink: `./install.sh`, then `/reload-skills` in open sessions

## Rules for skills here
- Only write what Claude can't know or reliably recall: exact field names, limits, version gates, footguns. No generic advice ("write clean code", "verify your work").
- Every skill sets `metadata.source` (doc URL) and `metadata.verified` (YYYY-MM-DD). Update `verified` only after re-checking the source page.
- Check facts against the live page on code.claude.com/docs before editing. Prefer the `.md` URL (e.g. `https://code.claude.com/docs/en/hooks.md`).
- Description: what it does, then "Use when ..." with real user phrases. Under 300 chars. Never "use in every session".
- No absolute home paths. Use `${CLAUDE_SKILL_DIR}` for bundled files.
- Never write a literal exclamation-backtick example (`!` + backtick command) after whitespace in SKILL.md: it executes on invocation.
- Side-effect skills get `disable-model-invocation: true`.
