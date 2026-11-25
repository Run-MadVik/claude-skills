# Worktrees reference

Source: https://code.claude.com/docs/en/worktrees

## Isolation checks (active with `--worktree` (not `--tmux`) or after `EnterWorktree`; also subagents/background sessions)
1. `Edit`/`Write`/`NotebookEdit` targeting the main checkout: blocked.
2. Bash/PowerShell/Monitor with cwd in the main checkout (or unverifiable): blocked.
3. Git redirects (`git -C`, `--git-dir`, `GIT_DIR`, `GIT_WORK_TREE`, `cd` into main before git): blocked.
4. Commands whose git target can't be parsed (`${!name}`, runtime-built commands): blocked, cannot be disabled.
- Not tracked: non-git shell writes (`cp`, `>`) into the main checkout; permissions/sandbox govern those.

## Exit cleanup detail
- Another session in the worktree → kept (`Worktree kept at`).
- Other branch checked out with new commits → prompt; that branch is always kept.
- State unverifiable → prompt, never silent removal.
- Windows: junctions/dir symlinks are deleted as links only.

## Resume behavior
- Resuming a session that ended isolated (without exit) returns to its worktree, also for `-p --continue/--resume` and Agent SDK.
- `<name>` for resume = folder under `.claude/worktrees/`, with `/` in place of `+`.
- Deleted worktree → resumes in launch dir with a notice.
- Launch from the main checkout when in doubt.
- Resume messages: `no longer exists` (fine, continues unisolated), `Could not verify` (transient, retry), `Did not re-enter` (unsafe, binding cleared), `Could not re-enter` (binding kept; usually launched from inside the worktree).

## Reusing a name with `"fresh"`
Resets to the default branch only if: no sandbox restricting writes, no uncommitted/untracked changes, still on the Claude branch, and no own commits (or PR merged + remote branch deleted). Otherwise reopens at old tip. With sandbox: `git fetch origin`, then use a new name.

## PR/MR fetch
- github.com → `pull/<n>/head`; gitlab.com → `merge-requests/<n>/head`.
- `Cannot use PR/MR #n`: both refs exist at different commits.
- `Failed to fetch PR/MR #n`: auth prompt needed; load key into `ssh-agent`, run `git fetch` once manually.

## Non-git VCS hooks (settings.json)
```json
{
  "hooks": {
    "WorktreeCreate": [
      { "hooks": [ { "type": "command",
        "command": "bash -c 'NAME=$(jq -r .name); DIR=\"$HOME/.claude/worktrees/$NAME\"; svn checkout https://svn.example.com/repo/trunk \"$DIR\" >&2 && echo \"$DIR\"'" } ] }
    ]
  }
}
```
- Reads `name` from stdin JSON; stdout must be exactly the directory path.
- Pair with `WorktreeRemove`. Schemas: https://code.claude.com/docs/en/hooks#worktreecreate
- Hook dirs must be outside any git repo. `/batch` outside git needs this hook.

## Shared with the main checkout
- `.git` dir. Without sandbox, `claude` in a worktree subdirectory can hit `index.lock`.
- Project-scope plugins load.
- "Don't ask again" Bash rules save to the main checkout's `.claude/settings.local.json` (apply to all worktrees).
- If the worktree lacks `.claude/skills`/`agents`/`commands` (gitignored), the main checkout's load.

## Desktop app
- Settings, hooks, skills, agents, commands, `.mcp.json` load from the main root; hooks run there. `CLAUDE.md` and `.claude/rules/` load from the worktree.
- Docs: https://code.claude.com/docs/en/desktop#run-a-session-in-its-own-worktree

## Settings
- `worktree.baseRef`: `"fresh"` | `"head"`.
- `worktree.bgIsolation`: `"none"` lets background sessions edit without a worktree.
- `permissions.blockWritesOutsideWorkingDirectories`: removes EnterWorktree/ExitWorktree.
- `cleanupPeriodDays`: sweep age.

## Errors and caveats
- `Can only use --worktree in a git repository`: `git init` + first commit, add a hook, or drop `--worktree`.
- `belongs to a different repository` / `is a leftover worktree`: new name, or delete the stale dir.
- `Refusing to use <path> as an isolation worktree`: launch from main checkout or recreate the worktree.
- `Claude Code can't enter the worktree`: hook printed a bad path or dir was deleted.
- Git LFS: worktrees get pointer files; run `git lfs pull` inside.
- `git replace` objects not applied; create the worktree manually with `git worktree add`.
- Symlinked `.claude`, `.claude/worktrees`, or worktree dir: refused.
- Partial clone message: follow its fetch step, retry.
