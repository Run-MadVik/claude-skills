# kit plugin repo

Personal Claude Code plugin `kit` (skills, agents, hooks), also a marketplace (`run-madvik`). Loaded in place from this repo after `./install.sh`, so edits apply on `/reload-plugins`.

## Layout
- `skills/<name>/SKILL.md` (commands are skills too, invoked `/kit:<name>`), `agents/<name>.md`, `hooks/hooks.json` + `hooks/scripts/*.py`, `rules/*.md` (linked into `~/.claude/rules/kit-*.md` by `scripts/install-rules.sh`; plugins can't ship rules).

## Commands
- Lint all: `python3 scripts/lint-skills.py skills`
- Lint one: `python3 scripts/lint-skills.py skills/<name>`
- Hook tests: `python3 -m unittest discover -s tests`
- Validate plugin: `claude plugin validate .`
- Install on a machine: `./install.sh`, then `/reload-plugins`

## Rules for content here
- Only write what Claude can't know or reliably recall: exact field names, limits, version gates, footguns. No generic advice ("write clean code", "verify your work").
- Every skill sets `metadata.source` (doc URL) and `metadata.verified` (YYYY-MM-DD). Update `verified` only after re-checking the source page.
- Check Claude Code facts against the live page on code.claude.com/docs (prefer `.md` URLs, e.g. `https://code.claude.com/docs/en/hooks.md`); framework facts against that framework's official docs.
- Description: what it does, then "Use when ..." with real user phrases. Under 300 chars. Never "use in every session".
- No absolute home paths. Use `${CLAUDE_SKILL_DIR}` / `${CLAUDE_PLUGIN_ROOT}` for bundled files.
- Never write a literal exclamation-backtick example (`!` + backtick command) after whitespace in SKILL.md: it executes on invocation.
- Side-effect skills get `disable-model-invocation: true`.
- Agents: read-only ones use `disallowedTools: Write, Edit, NotebookEdit` (keeps MCP tools); plugin agents ignore `hooks`, `permissionMode`, `mcpServers`.
- Hooks: Python stdlib, fail open, per-hook off switch via `KIT_HOOKS_OFF=<id,...>`; every hook has a test in `tests/`.
