# Artifacts reference

Source: https://code.claude.com/docs/en/artifacts

## Commands and keys

- `/artifacts`: list own + shared artifacts (current session first). `Enter` open/attach, `o` open, `c` copy link, `d` delete (owned, permanent).
- `Ctrl+]`: reopen the session's latest artifact.
- `/design [brief]`: Claude Design canvas (v2.1.234+). Export artboards as PNG/PDF.
- `/tasks`: comment watches (System tasks / Monitors).
- `/add-dir`, `--add-dir`: let Claude read files outside the working dir without prompts.

## Env and settings

- `CLAUDE_CODE_ARTIFACT_AUTO_OPEN=0`: don't open the browser on publish.
- `CLAUDE_CODE_ARTIFACT_PUBLISH_EDITS=0`: disable one-step edit+publish (restart needed).
- Disable: `/config` Artifacts row, `"enableArtifact": false`, `CLAUDE_CODE_DISABLE_ARTIFACT=1`, or `Artifact` in `permissions.deny`. `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` also turns them off. Project-level `true` can't re-enable.
- `WebFetch(domain:claude.ai)` deny/ask applies to artifact reads.

## Permission prompts (outside bypassPermissions)

Asks before: first publish in plan mode; any publish declaring capabilities; changing a publicly shared artifact (once per conversation) and each comment reply on it; first publish from a scheduled-task turn; publishing a file Claude can't read without approval.

## Sharing

- Private by default. Share control in page header: org people/everyone (Team/Enterprise), shared folder, or public link (Team/Enterprise: Owner must enable External sharing).
- Viewers see versions; editors (Team/Enterprise) republish via Claude. On a stale-copy conflict Claude merges onto the newer version.
- Public, unsigned viewers: no comments, no live connector data.

## Comments (v2.1.221+, auto-replies v2.1.228+)

- Claude reads on request, or when an editor uses **Send to Claude** / `@claude` (activated thread). Replies/resolves only activated threads.
- Auto-reply cap: 60 per artifact per hour. Pause: `Ctrl+C` at idle empty prompt. Stop one: stop its task in `/tasks`. Stop all: `Ctrl+X Ctrl+K` twice in 3s.
- `Stopped watching ...`: republish to restart.

## Live connectors (v2.1.209+)

- Fetch on load, optional interval/refresh control; cached in the viewer's browser.
- Each viewer uses their own connectors and approves before the first call. Side-effect actions run as whoever clicks.
- Org toggle: **Organization settings > Capabilities > Enable artifact connectors**.

## Availability

- Plans: Pro, Max, Team, Enterprise. claude.ai login only (no API key/gateway/cloud creds). Anthropic API only (not Bedrock/Vertex/Foundry). Not with CMEK, HIPAA, ZDR.
- CLI v2.1.183+, desktop 1.13576.0+. Off by default in Agent SDK, GitHub Action, MCP-server contexts, and when `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` is set.
- Network allowlist: `*.claudeusercontent.com`, `claude.ai`, `api.anthropic.com`; optional Google Fonts; library CDNs listed in SKILL.md.

## Templates

Claude Design, Claude Docs (needs the Claude Docs connector), Sheets, Whiteboards, Data. Team/Enterprise: template enabled at `claude.ai/admin-settings/artifacts`. Ask Claude to list available templates.
