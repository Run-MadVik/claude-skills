---
name: browse-obscura
description: Reads, screenshots and scrapes web pages with the Obscura headless browser, via a one-shot CLI helper or the obscura MCP tools for multi-step sessions. Use when the user says "open this page", "scrape these URLs", "screenshot this site", "what does localhost:3000 show", or a page needs JS to render.
argument-hint: "[url or task]"
allowed-tools: Bash(sh ${CLAUDE_SKILL_DIR}/scripts/web.sh *)
metadata:
  source: obscura --help (obscura 0.2.7, ~/.local/bin/obscura)
  verified: 2026-11-25
---

# Browsing with Obscura

Request: $ARGUMENTS

## Pick the tool
- **One shot, no clicks** (read, screenshot, one JS value, many URLs): `sh ${CLAUDE_SKILL_DIR}/scripts/web.sh ...`. Output lands in Bash, no MCP round trips.
- **Stateful** (log in, click, fill forms, follow cookies across pages): `mcp__obscura__browser_*` tools (load via ToolSearch). Start with `browser_navigate`, read with `browser_markdown` or `browser_snapshot`, act with `browser_click` / `browser_fill_form` / `browser_press_key`, wait with `browser_wait_for_text`. Save a session with `browser_storage_state`, restore with `browser_set_storage_state`.

## Helper
```
web.sh read  URL [markdown|text|links|html|assets|cookies]
web.sh eval  URL 'js expression'        # prints the value
web.sh shot  URL out.png                # prints the path; Read it to view
web.sh raw   URL out-file               # raw bytes (JSON, images); no JS runs
web.sh batch 'js expression' URL...     # JSON: results[].{url,title,eval}
```
Write screenshots and raw files to the scratchpad, not the repo.

## Footguns
- Loopback/RFC1918 hosts are blocked unless `--allow-private-network`. The helper and the user's MCP server both pass it.
- `fetch --file` batch mode is raw only (no JS, status lines). For rendered batches use `scrape` (the helper's `batch`).
- `--wait N` given explicitly is a fixed delay; omitted, it settles adaptively (5 s cap). Pass it only when content loads late.
- `--dump assets` lists sub-resource URLs one JSON object per line; `--dump cookies` includes HttpOnly cookies.
- `fetch --selector` only waits for an element (warns after 5 s, then dumps the whole page); it does not extract. To extract, `eval` with `document.querySelector(...).innerText`.
- Long pages: pipe `read` through `head`, or `eval` just the part you need.
