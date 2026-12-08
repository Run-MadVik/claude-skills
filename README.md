# kit

A [Claude Code](https://code.claude.com) plugin: backend (Python, Django, FastAPI, Node, MySQL, Redis) and agentic-engineering skills, review and builder subagents, workflow commands, and safety/quality hooks.

This repo is both the `kit` plugin and the `run-madvik` marketplace that lists it.

## Install

In Claude Code:

```
/plugin marketplace add Run-MadVik/claude-skills
/plugin install kit@run-madvik
```

Or from a shell:

```sh
claude plugin marketplace add Run-MadVik/claude-skills
claude plugin install kit@run-madvik
```

Run `/reload-plugins` in any open session. Skills are namespaced: invoke them as `/kit:<skill>` (for example `/kit:review`), and subagents appear as `kit:<agent>`.

### Optional: path-scoped rules

Plugins can't ship rules, so `rules/*.md` (Python and TypeScript conventions) are installed separately. They symlink into `~/.claude/rules/kit-*.md`:

```sh
git clone https://github.com/Run-MadVik/claude-skills.git
claude-skills/scripts/install-rules.sh
```

### Team install

Commit this to a project's `.claude/settings.json` so collaborators are prompted to add the marketplace when they trust the folder:

```json
{
  "extraKnownMarketplaces": {
    "run-madvik": {
      "source": { "source": "github", "repo": "Run-MadVik/claude-skills" }
    }
  },
  "enabledPlugins": {
    "kit@run-madvik": true
  }
}
```

### Update and uninstall

```sh
claude plugin marketplace update run-madvik
claude plugin update kit@run-madvik
claude plugin uninstall kit@run-madvik
```

Auto-update is off by default for third-party marketplaces; turn it on in `/plugin` → **Marketplaces**.

## What's inside

### Workflow commands

| Command | What it does |
|---|---|
| `/kit:plan` | Plan via the `planner` subagent, wait for approval |
| `/kit:feature` | Write a plan file, stop for approval, then implement |
| `/kit:tdd` | Strict red-green-refactor via `tdd-guide` |
| `/kit:review` | Route a diff to stack-specific reviewer subagents in parallel |
| `/kit:verify` | Stack-detected lint, format, types, tests, migration checks |
| `/kit:build-fix` | Run the build and hand errors to `build-error-resolver` |
| `/kit:test-coverage` | Find uncovered changed lines and write tests for them |
| `/kit:council` | Skeptic, Pragmatist and Critic subagents debate a decision |
| `/kit:santa-method` | Two independent `agent-evaluator` grades of one output |
| `/kit:self-evaluation` | Score your own deliverable with cited evidence |
| `/kit:harness-audit` | Audit a repo's Claude Code setup |
| `/kit:learn` | Turn a session's lesson into a draft skill or rule |
| `/kit:skill-stocktake` | Find overlapping or stale skills |

### Backend skills

`python-style`, `python-testing`, `python-tooling`, `django`, `fastapi`, `node-backend`, `mysql`, `redis`, `airflow-celery`, `docker`, `api-design`, `backend-security`, `resilience`

### Agentic-engineering skills

`agent-architecture-audit`, `agent-debugging`, `agent-harness-construction`, `agent-security`, `eval-harness`, `llm-cost-caching`, `loop-design-check`, `mcp-server-python`, `rag-build`, `structured-extraction`

### Claude Code skills

`artifact-best-practices`, `automate-hooks`, `browse-obscura`, `claude-memory`, `create-subagent`, `improve-prompt`, `orchestrate-workflows`, `run-agent-team`, `run-headless`, `setup-large-codebase`, `setup-mcp`, `setup-permissions`, `skill-builder`, `use-goal`, `use-worktrees`

### Subagents

Reviewers: `python-reviewer`, `django-reviewer`, `fastapi-reviewer`, `typescript-reviewer`, `database-reviewer`, `security-reviewer`, `silent-failure-hunter`, `pr-test-analyzer`, `type-design-analyzer`, `rag-pipeline-reviewer`, `commit-reviewer`

Builders and helpers: `planner`, `architect`, `tdd-guide`, `build-error-resolver`, `agent-evaluator`, `harness-optimizer`, `loop-operator`

### Hooks

All hooks are Python stdlib and fail open.

| Id | Event | What it does |
|---|---|---|
| `destructive` | PreToolUse Bash | Denies irreversible commands (`rm -r` outside the project, `DROP TABLE`, force-push to main) |
| `push` | PreToolUse Bash | Sends every `git push` to your permission prompt |
| `devserver` | PreToolUse Bash | Denies foreground dev servers that would hang the call |
| `commit-hygiene` | PreToolUse Bash | Warns on debug leftovers and non-Conventional-Commit messages |
| `secrets` | PreToolUse Read/Grep/Edit/Write/Bash | Keeps `.env` files and live credentials out of context and commits |
| `docsprawl` | PreToolUse Write | Nudges against creating stray docs files |
| `ruff` | PostToolUse Edit/Write | Runs the project's own ruff format + fix |
| `jsfmt` | PostToolUse Edit/Write | Runs the project's own prettier/eslint from `node_modules/.bin` |
| `notify` | Stop, Notification | macOS desktop notification (no-op elsewhere) |

Turn hooks off per shell with `KIT_HOOKS_OFF`, a comma-separated list of ids, or `all`:

```sh
export KIT_HOOKS_OFF=notify,jsfmt
```

## Development

Clone and run `./install.sh`. It lints, registers the clone as a local marketplace, installs `kit` from it (loaded in place, so edits apply on `/reload-plugins`), and links the rules.

```sh
python3 scripts/lint-skills.py skills      # lint skills
python3 -m unittest discover -s tests      # hook tests
claude plugin validate .                   # validate manifests
```

For a one-off session without installing: `claude --plugin-dir .`

## License

[Apache 2.0](LICENSE)
