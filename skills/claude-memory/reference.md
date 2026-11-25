# Memory reference (from code.claude.com/docs/en/memory)

## CLAUDE.md locations (load order, broad -> specific; all concatenated, none override)
- Managed: macOS `/Library/Application Support/ClaudeCode/CLAUDE.md`, Linux/WSL `/etc/claude-code/CLAUDE.md`, Windows `C:\Program Files\ClaudeCode\CLAUDE.md`. Or `claudeMd` key in managed-settings.json. Can't be excluded.
- User: `~/.claude/CLAUDE.md`, `~/.claude/rules/` (load before project rules).
- Project: `./CLAUDE.md` or `./.claude/CLAUDE.md`; `.claude/rules/**/*.md`.
- Local: `./CLAUDE.local.md`, appended after CLAUDE.md in the same dir.
- Ancestors of cwd load at launch (root first, cwd last). Subdirectory files load once Claude reads/edits a file there.
- `--add-dir` dirs: not loaded unless `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1` (path-scoped rules there still skipped).
- Monorepo noise: `claudeMdExcludes` globs on absolute paths (any settings layer, arrays merge; put in `.claude/settings.local.json`).

## Limits
- Launch-loaded CLAUDE.md: whole file up to 4 MiB (skipped entirely above). Target under 200 lines; warnings at startup and `/status` when over, or when combined files exceed a total.
- On-demand files (subdir CLAUDE.md + their imports, subdir rules, path-scoped rules): 40,000 chars on 200K window; 150,000 on 1M (200,000 on Opus/Sonnet 4.6). Rest truncated with a "read the rest" note.
- `MEMORY.md`: first 200 lines or 25KB. Over limit -> write succeeds but error asks to rewrite the index.
- Imports: max depth 4. External imports (outside cwd) in project files need one-time approval; user-scope files are trusted.
- `paths` brace expansion budget: 1,000 patterns / 4 MiB per rule. Literal `[` must be escaped: `'photos \[2024/**'`.
- Network-path symlinks (UNC, `/net`, `/Network`) are not followed.

## Path glob examples
| Pattern | Matches |
|---|---|
| `**/*.ts` | .ts anywhere |
| `src/**/*` | everything under src/ |
| `/*.md` | .md in base dir only |
| `src/components/*.tsx` | direct children only |
Base dir: project rules = dir containing `.claude`; user rules = session's primary working directory.

## Sharing rules
- Symlink into `.claude/rules/` (`ln -s ~/shared-rules .claude/rules/shared`). Targets outside cwd need external-import approval, then only non-`paths` rules load. `~/.claude/rules/` avoids the approval.

## AGENTS.md
- Default `claude-md-or-agents-md`: AGENTS.md read only if no CLAUDE.md / .claude/CLAUDE.md / CLAUDE.local.md in cwd or above (user and managed CLAUDE.md and rules don't count).
- Other values (`/config` -> Project instructions): `claude-md-and-agents-md`, `claude-md`, `managed-only`. Settings: `pluginConfigs."cc-plugin-agents-md@builtin".options.instructionFiles` in `~/.claude/settings.json`.
- Not read: `AGENTS.local.md`, `AGENTS.override.md`, `.agents/`. No `InstructionsLoaded` hooks for directly-read AGENTS.md.
- Remove old workarounds: a SessionStart hook printing AGENTS.md now duplicates it; a CLAUDE.md saying "read AGENTS.md" in words is unreliable -> use `@AGENTS.md`.
- Needs v2.1.277+.
- `/init` migrates `.cursor/rules`, `.cursorrules`, `.github/copilot-instructions.md` (more with `CLAUDE_CODE_NEW_INIT=1`). `/import` copies another agent's config.

## Auto memory settings
- Toggle: `/memory` (writes `autoMemoryEnabled` to user settings). Per project: `"autoMemoryEnabled": false`. Env: `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- Location override: `autoMemoryDirectory` (absolute or `~/`). Project-settings value obeys workspace trust.
- `modified` frontmatter timestamp is added automatically on write.
- Memory files survive `cleanupPeriodDays` transcript cleanup.
- Can't be turned back on inside background sessions or Claude-spawned sessions.

## Commands
- `/memory`: list/open/create memory files, toggle auto memory, open memory folder.
- `/context all`: verify loaded memory files.
- `/doctor prompt-audit [path]`: find stale/conflicting instructions (v2.1.283+). `/doctor`: proposes CLAUDE.md trims.
- `/init` (`CLAUDE_CODE_NEW_INIT=1` for interactive multi-phase).
- Compaction: root CLAUDE.md re-read from disk; nested and path rules reload on demand.

## Compaction
- Re-injected: system prompt, output style, project-root CLAUDE.md, unscoped rules, auto memory, plan-mode plan, a fresh git status. The skill listing (descriptions) does not reload.
- Re-read: up to 5 most recently modified files you touched; files over 5k tokens come back as a path only.
- Invoked skill bodies: 5k tokens each, 25k total, oldest dropped first.
- Summarized away: path-scoped rules (`paths:`) and nested CLAUDE.md (they reload only when a matching file is read again), earlier hook output, everything else said.
- Background commands and subagents keep running; Claude is reminded which ones.
- So: a rule that must persist goes in root CLAUDE.md or an unscoped rule; context that must come back after compaction goes in a SessionStart hook with matcher `compact`.
- Before compaction on a long task, write the current plan/state to a file so it can be re-read.
