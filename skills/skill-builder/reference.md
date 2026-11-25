# Skill reference (from code.claude.com/docs/en/skills)

## Locations (precedence: enterprise > personal > project)
- Personal: `~/.claude/skills/<name>/SKILL.md` (this device, all projects; not in cloud/Cowork sessions)
- Project: `.claude/skills/<name>/SKILL.md` (commit for the team). Nested `<subdir>/.claude/skills/` loads once Claude touches files there.
- Plugin: `<plugin>/skills/<name>/SKILL.md` → `/plugin:name`
- A skill wins over a `.claude/commands/<name>.md` with the same name. Skill folders may be symlinks.

## Frontmatter (all optional; `---` must be line 1; bad YAML = loads with no fields)
| Field | Notes |
|---|---|
| `name` | `/` command name. Default: directory name. |
| `description` | Recommended. What + when. Default: first body line. Listing cap 1,536 chars together with `when_to_use`. |
| `when_to_use` | Extra trigger phrases, appended to description. |
| `argument-hint` | Autocomplete hint, e.g. `"[issue-number]"`. |
| `arguments` | Named positional args, e.g. `arguments: [component, from, to]` → `$component`, … |
| `disable-model-invocation` | `true` = only the user can run it via `/name`. Description is not loaded into context. Use for side effects. |
| `user-invocable` | `false` = hidden from `/` menu; Claude can still load it. Use for background knowledge. |
| `allowed-tools` | Pre-approved tools for the invoking turn, e.g. `Bash(git add *) Bash(git commit *)`. Doesn't restrict other tools. |
| `disallowed-tools` | Tools removed while the skill is active. |
| `model` | Model for the turn (`/model` values or `inherit`). |
| `effort` | `low`/`medium`/`high`/`xhigh`/`max`. |
| `context` | `fork` = run as a subagent with the body as its prompt (no chat history). |
| `agent` | Subagent type with `context: fork` (`Explore`, `Plan`, `general-purpose` default, or custom). |
| `background` | With fork: default `true`; `false` waits for the result. |
| `hooks` | Hooks registered on invocation for the session. |
| `paths` | Globs that activate the skill, e.g. `paths: ["src/api/**"]`. |
| `shell` | `bash` (default) or `powershell` for `!` commands. |
| `metadata`, `license`, `compatibility` | Accepted, ignored by Claude Code. |

Portable subset (claude.ai upload / Skills API): only `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`. Any other key is a hard error there.

Booleans: `true/false/yes/no/on/off/1/0`.

## Substitutions
- `$ARGUMENTS`: all args. If no placeholder is present, `ARGUMENTS: ...` is appended.
- `$ARGUMENTS[N]` / `$N`: 0-based, shell-style quoting (`"hello world"` = one arg). A missing `$N` stays literal; a missing `$name` becomes empty.
- `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PROJECT_DIR}`, `${CLAUDE_SESSION_ID}`, `${CLAUDE_EFFORT}`. Plugins also get `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}`.
- `${CLAUDE_SKILL_DIR}` also works inside `allowed-tools`: `Bash(${CLAUDE_SKILL_DIR}/scripts/x.sh *)`.
- Escape a literal dollar sign with `\$1`.

## Dynamic context
- `` !`cmd` `` (must start a line or follow whitespace) or a ```` ```! ```` fenced block. Runs before Claude sees the content and is replaced by its output.
- 2-min timeout. A non-zero exit aborts the invocation (exit 1 from grep/diff-style commands is tolerated); add `|| true` if failure is acceptable.
- These commands never prompt for permission; a deny-rule match aborts the skill.

## Behavior & limits
- Only descriptions sit in context; the body loads on invocation and then **stays in context for the rest of the session**, so keep it short.
- After compaction: the first 5,000 tokens of each skill are re-attached (25k total budget).
- Listing budget ≈ 1% of the context window (`skillListingBudgetFraction`, or `SLASH_COMMAND_TOOL_CHAR_BUDGET`). On overflow, descriptions of the least-invoked skills are dropped first. `skillOverrides` with `"name-only"` lists a skill without its description; `skillListingMaxDescChars` changes the 1,536 cap.
- `/skill` at the start of a message runs it. Mid-sentence, it only permits Claude to run it.
- Supporting files: link them from SKILL.md (`[reference.md](reference.md)`); they're read on demand. Scripts are executed, not loaded.

## Test / debug
- `/skills` to list, `/context` to see what's loaded, `/reload-skills` if it doesn't appear.
- `claude --debug` shows YAML parse errors and refused names (`[names]`).
- Trigger test: ask in a fresh session using words from the description; also invoke `/name` directly.
- `/doctor` estimates listing cost; `/skill-doctor` shows per-skill cost and usage (find dead skills); `/doctor prompt-audit [path]` finds stale or contradictory instructions.
- `claude plugin validate ~/.claude/skills` finds SKILL.md files whose frontmatter doesn't parse (v2.1.233+).
- Deleted personal skills go to `~/.claude/skills/.trash/` first.
