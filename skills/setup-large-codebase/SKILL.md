---
name: setup-large-codebase
description: Sets up and runs Claude Code in a monorepo or large repo - where to launch, per-directory CLAUDE.md, claudeMdExcludes, Read deny rules, LSP plugins, worktree.sparsePaths, --add-dir, per-package skills. Use when the user says "monorepo", "large codebase", "huge repo", "too much context loaded", or "Claude reads generated/vendor files".
metadata:
  source: https://code.claude.com/docs/en/large-codebases.md
  verified: 2026-11-25
---

# Claude Code in monorepos and large codebases

Every setting below is independent: apply only what the repo's pain needs. Exact JSON for each is in [reference.md](reference.md).

## Rules
- `.claude/settings.json` is NOT inherited from parent dirs (CLAUDE.md is). A subdirectory's settings file must be self-contained.
- Relative permission paths (`Read(./...)`, `additionalDirectories`) anchor at the launch dir, not the repo root. `worktree.sparsePaths` is always repo-root-relative.
- Inside a `--worktree` session the cwd is the worktree root: only the root `.claude/settings.json` loads there. Put deny rules/hooks needed in worktrees at the root too.
- Shared and committed → `.claude/settings.json`. Personal → `.claude/settings.local.json` (gitignore it yourself if hand-created). Enforced org-wide → managed settings.
- Confirm what loaded with `/context all` (Memory files list). Trim an oversized CLAUDE.md with `/doctor`.

## 1. Pick the launch directory
- Repo root: access to every file; root CLAUDE.md at launch, subdir CLAUDE.md on demand. Use for cross-package work.
- A package/subsystem dir: that subtree only; loads its CLAUDE.md plus every ancestor's, none from siblings. Use for scoped work. Cheapest way to cut context.

## 2. Layer CLAUDE.md
- Root CLAUDE.md: repo-wide rules only (where to run scripts, commit prefix, never edit `generated/`).
- One CLAUDE.md per package/subsystem (`packages/api/`, `src/db/`) for its stack. Owners maintain it; review edits in PRs.
- Central alternative: `.claude/rules/*.md` with `paths:` globs, for one rule spanning scattered paths or one owner for all conventions.
- Prune rules that worked around older model limits after major releases. Optional: a `Stop` hook gets the transcript path and can propose CLAUDE.md updates.

## 3. Exclude CLAUDE.md you never need
- `claudeMdExcludes`: globs on absolute paths; start with `**/`. Skips CLAUDE.md and rules under the match. Arrays merge across scopes. Managed CLAUDE.md is never skipped.
- Static list, not per task. For changing focus, launch from that package instead.

## 4. Block reads of noise
- `.gitignore`d paths (`node_modules`, `dist`, `build`) already stay out of searches.
- Checked-in noise (vendored SDKs, committed codegen) → `permissions.deny` `Read(...)` rules. End dir patterns with `/**/*`.
- Launching from subdirs? Use `//`-absolute patterns in root `settings.local.json`.
- Limits: covers built-in file tools and recognized Bash reads (`cat`, `head`, `grep`, `find` with the path as arg, `< file`). `grep -r`/`find` over a parent dir and subprocesses still see denied files.

## 5. Code intelligence (fewer file reads)
- `/plugin install typescript-lsp@claude-plugins-official` (also Python, Go, Rust, ...). Needs the language server binary locally.
- Share via `enabledPlugins` in project settings; each person still installs.
- `Marketplace ... not found` → `/plugin marketplace add anthropics/claude-plugins-official`. `Plugin ... not found` → `/plugin marketplace update claude-plugins-official`.

## 6. Sparse worktrees
- `worktree.sparsePaths`: `--worktree` checks out only listed dirs + root-level files. List dirs, not files; include `.claude` to get root settings/rules. All worktrees in a session (incl. subagents) share one list.
- Add `worktree.symlinkDirectories: ["node_modules"]` to avoid duplicate installs.
- Local settings can add paths, not remove them. Worktree lifecycle details: see `use-worktrees`.

## 7. Cross-package / cross-repo access
- Committed: `permissions.additionalDirectories` (file access only; never loads CLAUDE.md, rules, or skills).
- One-off: `claude --add-dir ../shared` or `/add-dir` (loads skills; CLAUDE.md/rules only with `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1`).

## 8. Per-package skills
- `packages/api/.claude/skills/<name>/SKILL.md`, committed; loads when working there. Or a root skill with `paths:` frontmatter globs (e.g. `**/migrations/**`).
- From the root, skills from every touched subdir pile up (can be hundreds) and descriptions get dropped. Keep descriptions short, lead with request words ("writing tests in packages/api/").
- Shared across many dirs → root `.claude/skills/`. Shared across repos or versioned → plugin (`plugin:skill`).
- Find dead skills: OTel logs with `OTEL_LOG_TOOL_DETAILS=1`, watch `skill_activated` (`skill.name`, `invocation_trigger`).

## 9. When layering stops scaling
- Move reference content out of CLAUDE.md into skills; bundle skills/hooks/commands as a plugin in an internal marketplace owned by a platform team, pushed via managed settings.
- Existing code search/RAG index → expose as an MCP server instead of file reads.
- `SessionStart` hook: map launch dir → plugin, print a recommendation (stdout goes into context).

## Working on cross-package changes
- Give the shared change and all its call sites in one session.
- Plan mode first: the plan file is re-injected after compaction.
- Hooks for per-package lint/typecheck after edits.

## Setting up a repo (when asked to configure)
1. Inspect layout: package dirs, checked-in generated/vendored dirs, languages, existing `.claude/` and CLAUDE.md files.
2. Ask where the user usually launches (root vs package) if unclear; it decides relative vs `//` paths and which settings file each rule goes in.
3. Propose the minimal set of files from steps 2-8 with contents, then write them. Don't commit unless asked.
4. Verify: launch-dir `/context all`; a denied path read is refused.
