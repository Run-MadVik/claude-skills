---
name: manage-context
description: Keeps the Claude Code context window lean - delegate big reads, read only needed ranges, suggest /clear, /compact [focus], /context at the right moments, and keep must-survive rules compaction-safe. Use in every session, especially long tasks, big files, wide searches, task switches, or when context feels full.
metadata:
  source: https://code.claude.com/docs/en/context-window.md
  verified: 2026-11-25
---

# Manage the context window

Everything a tool returns stays in context and is re-sent every turn. Spend it deliberately.

## While working
- Read only what the task needs: use offsets/line ranges or search first, then read the hit. Don't re-read a file already in context unless it changed.
- Wide searches, many-file reads, full test/build logs, long web pages: hand to a subagent (or a context-saving tool such as context-mode / tokensave if installed) and keep only the summary.
- Pipe noisy commands through `tail`, `grep`, `head`, or `--quiet`; never dump whole logs or lockfiles.
- Keep responses short; don't echo file contents or diffs back to the user.
- Fewer MCP tool calls with large payloads; prefer the tool that returns the derived answer.

## Suggest to the user (one line, at the moment it applies)
- Switching to unrelated work: `/clear`.
- Long session before a new big step: `/compact focus on [what matters]`.
- Unsure what's using space: `/context` (live breakdown + suggestions); `/memory` to trim CLAUDE.md/auto memory.
- Only part of the history matters: `/rewind` -> **Summarize from here / up to here**.
- Compaction keeps hitting mid-task: `/autocompact [tokens]` to compact earlier, or a 1M-context model.
- Two failed attempts on the same fix: `/clear` + a rewritten prompt beats a third patch in polluted context.

## What survives compaction
- Re-injected: system prompt, output style, project-root CLAUDE.md, unscoped rules, auto memory, plan-mode plan, a fresh git status. The skill listing (descriptions) does not reload.
- Re-read: up to 5 most recently modified files you touched; files over 5k tokens come back as a path only.
- Invoked skill bodies: 5k tokens each, 25k total, oldest dropped first.
- Summarized away: path-scoped rules (`paths:`) and nested CLAUDE.md (they reload only when a matching file is read again), earlier hook output, everything else said.
- Background commands and subagents keep running; Claude is reminded which ones.
- So: a rule that must persist goes in root CLAUDE.md or an unscoped rule; context that must come back after compaction goes in a SessionStart hook with matcher `compact`.
- Before compaction on a long task, write the current plan/state to a file so it can be re-read.

## Startup cost (check with `/context`)
- Large CLAUDE.md, many MCP servers, and many skills all cost tokens before the first prompt. Suggest trimming CLAUDE.md under ~200 lines, disabling unused MCP servers, and moving procedures into skills.
