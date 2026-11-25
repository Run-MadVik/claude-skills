---
name: use-worktrees
description: Runs parallel Claude Code sessions in isolated git worktrees - claude --worktree, EnterWorktree/ExitWorktree, isolation worktree subagents, .worktreeinclude, cleanup and resume. Use when the user says "worktree", "claude -w", "work on two branches at once", "isolate this session", "review PR in a worktree", or sessions keep clobbering each other's files.
argument-hint: "[task or worktree name]"
metadata:
  source: https://code.claude.com/docs/en/worktrees.md
  verified: 2026-11-25
---

# Parallel sessions with worktrees

Request: $ARGUMENTS

## Rules
- A worktree = separate directory + own branch, sharing the repo's `.git` history and remote. Use it when two sessions (or subagents) would edit the same checkout. Read-only work doesn't need one.
- Fresh checkout: install deps (`npm install`, `uv sync`, ...) inside the worktree before building/testing. Gitignored files (`.env`) are NOT copied unless listed in `.worktreeinclude`.
- Inside an isolated session, edits/commands/git aimed at the main checkout are blocked. Work only under the worktree path. Don't fight the block with `cp`/redirects into the main checkout.
- Requires git. Non-git VCS needs `WorktreeCreate`/`WorktreeRemove` hooks (see [reference.md](reference.md)).
- Pick the right parallelism: worktrees isolate files; subagents split work in one session; agent teams (`run-agent-team`) coordinate sessions; workflows (`orchestrate-workflows`) fan out at scale.

## Start a session in a worktree (user runs in a terminal)
- `claude --worktree feature-auth` (or `-w`). Creates `.claude/worktrees/feature-auth/` on new branch `worktree-feature-auth`. No name → random (e.g. `bright-running-fox`).
- One terminal per task, each with a different name. Same name again → reopens the existing worktree.
- From a PR/MR: `claude -w "#1234"` (quote `#`), or pass a GitHub PR / GitLab MR URL → `.claude/worktrees/pr-1234`.
- Non-interactive: `claude -p --worktree name "task"`. Background: `claude --bg --worktree`.
- Interactive `--worktree` needs workspace trust: run plain `claude` once in the repo first.
- Suggest adding `.claude/worktrees/` to `.gitignore`.

## From inside the current session
- User asks to "work in a worktree" → call `EnterWorktree` (load via ToolSearch `select:EnterWorktree,ExitWorktree`). Leave with `ExitWorktree`.
- Paths outside `.claude/worktrees/` prompt the user for approval every time.
- Tools missing → `permissions.blockWritesOutsideWorkingDirectories` is on. Tell the user: restart with `claude --worktree`, or remove that key (check sources with `/status`).
- Hooks: `${CLAUDE_PROJECT_DIR}` stays at the main root; read the hook input `cwd` for the worktree path.

## Subagents in worktrees
- Ask "use worktrees for your agents", pass `isolation: "worktree"` to the Agent tool, or set `isolation: worktree` in `.claude/agents/*.md` frontmatter.
- Use for parallel agents editing overlapping files. Kept afterward only if they left changes/commits; report the kept path and branch so the user can merge.
- Subagent worktrees load CLAUDE.md/rules from the main conversation, not the worktree root.

## Base branch (`worktree.baseRef` in settings)
- `"fresh"` (default): branch from remote default branch (auto-fetch if >24h, 5s cap).
- `"head"`: branch from local HEAD, keeps unpushed commits.
- Can't name a branch. For a specific existing branch or location: `git worktree add ../proj-x -b x`, then `cd ../proj-x && claude`.

## `.worktreeinclude` (project root, `.gitignore` syntax)
```text
.env
.env.local
config/secrets.json
```
Copies only matching gitignored files. Applies to `--worktree`, subagent and desktop worktrees; ignored when a `WorktreeCreate` hook is set.

## Exit, cleanup, resume
- Clean + unnamed → auto-removed with its branch. Has changes/commits/named → prompt keep or remove. Remove deletes the work.
- `-p` runs don't clean up. Manual: `git worktree list`, `git worktree remove <path>` (`--force` if dirty; `git worktree unlock <path>` if locked).
- Subagent/background worktrees are swept after `cleanupPeriodDays` unless they hold unpushed work.
- Resume kept work from the main checkout: `claude --worktree <name> --resume <session-id>`. `--fork-session` starts in the launch directory instead.
- Before removing, confirm the branch is merged or pushed.

## Workflow for parallel tasks
1. Split work into tasks touching disjoint areas; name each worktree after its task.
2. Ensure `.worktreeinclude` covers needed secrets and `.claude/worktrees/` is gitignored.
3. Give the user one `claude -w <name>` command per task (or spawn `isolation: "worktree"` subagents).
4. In each worktree: install deps, do the work, run tests, commit on the worktree branch.
5. Merge/PR each branch from the main checkout, then remove the worktrees.

Errors, hooks, LFS/submodule caveats, desktop behavior: [reference.md](reference.md).
