---
name: claude-memory
description: How to write CLAUDE.md, CLAUDE.local.md, AGENTS.md, .claude/rules/, and auto memory (MEMORY.md + topic files) so instructions load and get followed. Use in every session, whenever saving or recalling a memory, "remember this", editing CLAUDE.md or rules, or when instructions seem ignored.
metadata:
  source: https://code.claude.com/docs/en/memory.md
  verified: 2026-11-25
---

# Claude memory: instruction files and auto memory

## Top rules
- Memory files are context, not enforcement. Anything that must always happen (before commit, after edit, block a path) goes in a hook or `permissions.deny`, not prose.
- Concrete and verifiable beats vague: "Use 2-space indentation", "Run `npm test` before committing", "API handlers live in `src/api/handlers/`".
- Each file under 200 lines. Headers + bullets, no dense paragraphs. Emphasis ("IMPORTANT") only on a single rule that keeps getting skipped.
- No contradictions across files: Claude picks one arbitrarily. Fix the conflict, don't add a louder rule.
- "Remember X" -> auto memory. "Add this to CLAUDE.md" -> CLAUDE.md. Don't mix them up.
- Never save what the repo already says (layout, architecture, deps, fixes in git history) or what CLAUDE.md already says.

## Where it goes
| Content | File |
|---|---|
| Team-wide facts every session needs: build/test/lint commands, conventions, gotchas | `./CLAUDE.md` or `./.claude/CLAUDE.md` (committed) |
| Personal per-project (sandbox URLs, test data) | `./CLAUDE.local.md` (gitignore it) |
| Personal, all projects | `~/.claude/CLAUDE.md` or `~/.claude/rules/*.md` |
| Only matters for some files | `.claude/rules/<topic>.md` with `paths:` |
| Multi-step procedure or occasional task | a skill, not CLAUDE.md |
| Must-hold rule | hook / settings |
| Learned preference, correction, project context, external pointer | auto memory |
| Org-wide guidance | managed CLAUDE.md (enforce with managed settings) |

Add to CLAUDE.md when: the same mistake happens twice, review catches something Claude should have known, you repeat a correction from last session, or a new teammate would need it.

## Writing CLAUDE.md
- Include: exact commands, non-default conventions, pitfalls, misleading code, repo-external decisions, rationale for surprising rules.
- Exclude: directory trees, dependency lists, architecture overviews (Claude can read them).
- `@path` imports organize but do NOT save context: imported files load with the parent. Relative to the importing file, max 4 hops, escape spaces as `@Design\ Docs/x.md`, backticked `` `@x` `` stays literal.
- `<!-- block HTML comments -->` are stripped before injection: use them for maintainer notes.
- Start from `/init`; then add only what Claude couldn't discover.
- Repo already has `AGENTS.md`: don't duplicate it. Either rely on it (read only when no CLAUDE.md/CLAUDE.local.md on the path) or make CLAUDE.md start with `@AGENTS.md` then Claude-only sections. Prefer the import over a symlink (Windows, Edit refuses symlinks).
- Owns commit/PR rules? Turn off built-ins with `includeGitInstructions` and set `attribution`.

## Writing rules (`.claude/rules/`)
- One topic per file, descriptive name (`testing.md`, `api-design.md`); subdirs allowed.
- `paths` is the only frontmatter field read. Quote globs:
  ```markdown
  ---
  paths:
    - "src/**/*.{ts,tsx}"
  ---
  ```
- No `paths` = loads every session. With `paths` = loads when a matching file is Read/Written/Edited (or `cat`/`head`'d).
- Bad YAML silently drops `paths` and loads always; check with `claude --debug`.
- On-demand files (path rules, subdir CLAUDE.md) are truncated past ~40K chars (200K window). Check `wc -m`.

## Writing auto memory
Location: `~/.claude/projects/<project>/memory/` (shared by all worktrees of a repo; machine-local).

1. Check for an existing memory covering it; update that file instead of duplicating. Delete memories that proved wrong.
2. One fact per file, short kebab-case filename:
   ```markdown
   ---
   name: prefers-pnpm
   description: User uses pnpm, never npm, in all JS projects
   metadata:
     type: feedback
   ---

   Use pnpm for installs and scripts, never npm.
   **Why:** lockfile is pnpm-lock.yaml; npm broke CI once.
   **How to apply:** any install/run command in JS repos. See [[ci-setup]].
   ```
3. Types: `user` (role, expertise, preferences), `feedback` (corrections and confirmed approaches, with Why/How to apply), `project` (ongoing work, deadlines, decisions not in code; convert relative dates to absolute), `reference` (URLs, dashboards, trackers).
4. Add one line to `MEMORY.md`: `- [Title](file.md) — hook`. Never put memory content in the index.
5. `MEMORY.md` loads only its first 200 lines / 25KB: keep one line per entry, merge or drop stale ones. Topic files load on demand.
- Save only what helps a future session. Skip debugging fixes, file paths, anything derivable.
- Recalled memories are background, possibly stale: verify a named file/flag/function still exists before relying on it.
- Write descriptions so relevance is obvious from the index line alone.

## Agents and memory
- Subagents do not load the main conversation's auto memory; forks do (they inherit the conversation and system prompt).
- Give a subagent persistent memory with the `memory` field in its definition; it gets its own directory.
- Put what a subagent needs in its prompt or definition, not in the main auto memory.

## Debugging "Claude ignores my instructions"
1. `/context all` -> check **Memory files** list. Missing = not loaded (wrong location, excluded, or subdir file not yet triggered).
2. Too long or conflicting? Trim, split into path rules, resolve conflicts. `/doctor prompt-audit` finds stale/contradictory instructions.
3. Too vague? Make it verifiable.
4. Lost after `/compact`? Only root CLAUDE.md is re-injected; conversation-only instructions vanish. Persist them in CLAUDE.md.
5. Needs a fixed lifecycle point -> hook. Needs system-prompt level -> `--append-system-prompt`.
6. `InstructionsLoaded` hook logs which files load and why.

Locations, limits, settings and AGENTS.md details: [reference.md](reference.md).
