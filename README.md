# Claude Skills

Personal [Claude Code](https://code.claude.com) skills. Each `skills/<name>/` holds a `SKILL.md` (plus optional bundled files) and is symlinked into `~/.claude/skills/`.

## Install

```sh
git clone https://github.com/Run-MadVik/claude-skills.git
cd claude-skills
./install.sh
```

Then run `/reload-skills` in any open Claude Code session. `install.sh` lints first, skips reserved names, and prunes links to deleted skills.

## Skills

| Skill | What it does |
|---|---|
| `artifact-best-practices` | Rules and review checklist for Claude Code artifacts |
| `automate-hooks` | Design, write, test and debug Claude Code hooks |
| `browse-obscura` | Read, screenshot and scrape pages with the Obscura headless browser |
| `claude-memory` | Write and fix CLAUDE.md, AGENTS.md and `.claude/rules/` |
| `create-subagent` | Write custom subagent definitions (`.claude/agents/*.md`) |
| `improve-prompt` | Rewrite a prompt using the official prompt-library patterns |
| `orchestrate-workflows` | Plan and run dynamic multi-agent workflows |
| `run-agent-team` | Launch and steer agent teams |
| `run-headless` | Run Claude Code with `claude -p` and in GitHub Actions |
| `setup-large-codebase` | Configure Claude Code for monorepos and large repos |
| `setup-mcp` | Add, configure and debug MCP servers |
| `setup-permissions` | Permission rules, modes and the Bash sandbox |
| `skill-builder` | Create or improve skills in this repo |
| `use-goal` | Write `/goal` completion conditions |
| `use-worktrees` | Parallel sessions in isolated git worktrees |

## Lint

```sh
python3 scripts/lint-skills.py skills          # all
python3 scripts/lint-skills.py skills/<name>   # one
```

## License

[Apache 2.0](LICENSE)
