# Config snippets

Source: https://code.claude.com/docs/en/large-codebases

## claudeMdExcludes
```json
{ "claudeMdExcludes": ["**/packages/web/**"] }
```
- `"**/packages/*/CLAUDE.md"`: every package's CLAUDE.md, keep root
- `"**/packages/legacy-*/**"`: matching packages incl. rules
- `"/home/user/monorepo/legacy/CLAUDE.md"`: one file

## Read deny rules
```json
{
  "permissions": {
    "deny": [
      "Read(./**/dist/**/*)",
      "Read(./**/build/**/*)",
      "Read(./**/*.generated.*)",
      "Read(./**/vendor/**/*)"
    ]
  }
}
```
Launching from subdirs: `"Read(//absolute/path/to/repo/**/vendor/**/*)"` in root `.claude/settings.local.json`.

## Sparse worktree
```json
{
  "worktree": {
    "sparsePaths": [".claude", "packages/api", "packages/shared"],
    "symlinkDirectories": ["node_modules"]
  }
}
```
Sparse worktrees set `extensions.worktreeConfig` in `.git/config`; Claude Code removes it after the last worktree if it added it.

## Cross-package access
```json
{ "permissions": { "additionalDirectories": ["../shared", "../web"] } }
```
```bash
CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1 claude --add-dir ../shared
```

## Per-package skill
```markdown
---
name: api-testing
description: Testing patterns for the API package. Use when writing or modifying tests in packages/api/.
---
## Running tests
- All: `npm test`; single: `npm test -- src/__tests__/routes/users.test.ts`
```

## Full example (launch from packages/api/)
`packages/api/.claude/settings.json`:
```json
{
  "worktree": {
    "sparsePaths": [".claude", "packages/api", "packages/shared"],
    "symlinkDirectories": ["node_modules"]
  },
  "permissions": {
    "additionalDirectories": ["../shared"],
    "deny": ["Read(./**/dist/**/*)", "Read(./**/build/**/*)"]
  }
}
```
Root `.claude/settings.json` (worktree sessions load only this):
```json
{ "permissions": { "deny": ["Read(./**/dist/**/*)", "Read(./**/build/**/*)"] } }
```
Layout:
```text
monorepo/
  CLAUDE.md
  .claude/settings.json            # deny rules for worktree sessions
  packages/
    api/
      CLAUDE.md
      .claude/settings.json        # worktree, additionalDirectories, deny
      .claude/skills/api-testing/SKILL.md
    web/
      CLAUDE.md
      .claude/skills/component-patterns/SKILL.md
    shared/
      CLAUDE.md
```
No `claudeMdExcludes` needed when launching from `packages/api/` (siblings already out of scope); add it to root `settings.local.json` if you also launch from root.
