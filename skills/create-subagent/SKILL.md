---
name: create-subagent
description: Writes or edits custom Claude Code subagent definitions (.claude/agents/*.md) with valid frontmatter, tight description, minimal tools. Use whenever creating, adding, defining, or modifying a subagent or custom agent, e.g. "make a reviewer agent", "add a subagent for X", "edit my agents".
argument-hint: "[what the agent should do]"
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  verified: 2026-11-25
---

# Create subagent

Request: $ARGUMENTS

## Rules
- One file per agent: Markdown, YAML frontmatter on line 1, body = the agent's whole system prompt (it does NOT get the Claude Code system prompt or chat history).
- `name` and `description` are required. Name: lowercase-hyphenated, no `:`. Filename should match.
- Description decides delegation: what it does + "Use when/after …". Specific enough to beat the other agents, 1–2 sentences (all descriptions share a 15k-token budget).
- Grant the fewest tools that work. Read-only agents: `tools: Read, Grep, Glob`. Omitting `tools` inherits everything.
- If an existing agent covers the job, edit it instead of adding one.

## Steps
1. **Scope.** Project-specific → `.claude/agents/`; every project → `~/.claude/agents/`. Ask only if unclear. Check that dir for a same-name or overlapping agent first.
2. **Frontmatter.** Add only fields the job needs (see table).
3. **Body.** Role in one line, then numbered steps, then exact output format for the report it returns. The caller only sees its final message, so it must contain the answer, not "done".
4. **Write the file.** No restart needed: `~/.claude/agents/` and `.claude/agents/` are watched. Restart if it's the first file in an `agents` dir that didn't exist at session start, or the dir came from `--add-dir`.
5. **Verify.** YAML valid (quote values with `: ` or `#`), every tool name real, description passes 3 should-route / 2 should-not phrasings.
6. **Report:** path, one prompt that should delegate to it, and how to invoke explicitly (`@agent-name` or "use the X agent").

## Frontmatter
| Field | Values / notes |
|---|---|
| `tools` | `Read, Grep, Bash` or YAML list. Use `skills:` to preload skills, not `Skill` here. |
| `disallowedTools` | Removed from inherited/listed tools. `Bash(git push *)` removes all of Bash. |
| `model` | `haiku` (cheap/fast), `sonnet`, `opus`, `fable`, full ID, or `inherit`. |
| `permissionMode` | `default`, `acceptEdits`, `auto`, `dontAsk`, `bypassPermissions`, `plan`. Ignored if main session is in bypass/acceptEdits/auto/plan. Plugin agents ignore `permissionMode`, `hooks`, `mcpServers`, `initialPrompt`. |
| `maxTurns` | Turn cap; output returned marked partial. |
| `skills` | Skills whose full content is preloaded at startup. |
| `mcpServers` | MCP servers for this agent only (not in plugin agents). |
| `hooks` | Agent-scoped hooks, e.g. `PreToolUse` validator script (not in plugin agents). |
| `memory` | `user` (`~/.claude/agent-memory/<name>/`), `project`, `local`. Persistent learnings. |
| `background` | `true` = always runs in background. |
| `effort` | `low` … `max`. |
| `isolation` | `worktree` = own git worktree. |
| `initialPrompt`, `omitClaudeMd`, `autoCompactWindow` (≥100000), `color` | Rarely needed. |

## Template
```markdown
---
name: code-reviewer
description: Reviews changed code for bugs and security issues. Use after writing or modifying code.
tools: Read, Grep, Glob, Bash
model: sonnet
---

You are a code reviewer.

1. Run `git diff` to see changes.
2. Read touched files for context.
3. Report findings: `file:line — issue — fix`, most severe first. Say "no issues" if none.
```

Full docs: https://code.claude.com/docs/en/sub-agents
