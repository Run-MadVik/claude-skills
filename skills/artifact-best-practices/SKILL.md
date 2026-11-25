---
name: artifact-best-practices
description: Rules and a review checklist for building better Claude Code artifacts (single-page HTML/MD published to claude.ai) - when to make one, CSP and size limits, live connector data, downloads, updating, sharing, token cost. Use when making, reviewing or fixing an artifact, dashboard page, PR walkthrough, "review this artifact", "why is my artifact broken/empty".
argument-hint: "[artifact URL or .html/.md file to review]"
metadata:
  source: https://code.claude.com/docs/en/artifacts.md
  verified: 2026-11-25
---

# Artifact best practices

Complements the built-in `artifact-design` skill (load that for visual design). This one covers what the platform allows and what makes an artifact worth opening.

## Modes

- **`$ARGUMENTS` is a URL or file:** review it. Read it (`Artifact` action `read` for a URL, Read for a file), run the checklist below, and report findings as `severity | issue | fix`, most severe first. Offer to apply fixes and republish to the same URL. Don't rewrite unasked.
- **Building one:** follow the rules while writing, then run the checklist before publishing.

## Hard constraints (the page breaks if violated)

- One self-contained page: `.html`, `.htm` or `.md`, UTF-8 (no `U+FFFD`), rendered size at most 16 MiB. No backend, no routes, no viewer auth.
- Strict CSP. Allowed externally: Google Fonts, and scripts from cdnjs, `cdn.tailwindcss.com`, `code.jquery.com`, and jsDelivr `/npm/` paths (unpkg is NOT allowed). Everything else (images, CSS, fonts, scripts) is blocked: inline CSS/JS, embed images as data URIs.
- `fetch`/XHR/WebSocket reach only the page's own origin and Google Fonts. Live data must go through claude.ai connectors (runtime capability), never direct API calls.
- Pages can't start downloads (`data:`/`blob:` links and `a.click()` are blocked). Use the downloads capability for CSV/PNG export.
- Local MCP servers (`.mcp.json`) can feed data at build time only; the published page can call only the user's claude.ai connectors.
- Load the `artifact-capabilities` skill before declaring any capability or writing `window.claude.*` code.

## When to make one

- Output is easier to see than read: annotated diffs, charts, option grids, timelines, triage boards, live status.
- A document others will read/edit (spec, proposal) goes to Claude Docs, not an HTML page. In-repo docs (README) stay files. A named format (`.csv`, `.docx`) means a file, not an artifact.
- Not for a plain answer that fits in a few terminal lines.

## Making it better

- **Lead with the answer.** Summary/verdict first, detail below. Each section earns its place.
- **Reuse the URL.** Updating a page means republishing to the same URL; a new session needs the URL or `/artifacts` attach, otherwise it creates a duplicate. Long tasks: republish as progress lands.
- **Bring results back.** For triage/choices, add a "Copy as prompt" button producing text to paste back into the terminal.
- **Interactive only when it pays.** Sliders/toggles for tuning; otherwise static. Every control costs tokens.
- **Cheap visuals.** SVG or HTML/CSS diagrams over raster images; summarize large datasets instead of inlining rows.
- **On-brand.** Use the project's design tokens (CLAUDE.md or theme file) over defaults; the prompt overrides both. Google Fonts or inlined `@font-face`, always with a fallback stack.
- **Linkable views.** Tabbed/sectioned pages get anchors (`#overview`) so per-section links can be shared.
- **Live sections fail soft.** Each connector-backed section shows a fallback naming the connector it needs; viewers may decline, lack the connector, or be public/unsigned. Use only tool names the connector actually exposes.
- **Title and icon** match the content; one generic icon word.

## Review checklist

1. Self-contained: no blocked external URLs (images, CSS, fonts, scripts off the allowlist); no `fetch` to third-party hosts.
2. No self-started downloads; export buttons use the downloads capability.
3. Size: no large raster data URIs; well under 16 MiB.
4. Answer is above the fold; no filler sections; data summarized, not dumped.
5. Works in light and dark, readable at narrow width, semantic headings, alt text/labels on controls, sufficient contrast.
6. Live sections: a connector-backed page can't be shared to a public link on any plan; declared tool names exist on the connector; each has a fallback message; nothing sensitive shown when shared (calls run as the viewer, live-shared calls as the owner).
7. Interactivity justified; JS has no console errors for empty/missing data.
8. Right medium: not something that should be a Claude Docs doc, a repo file, or terminal text.
9. Updates go to the existing URL, not a new artifact.
10. No impersonation of real people/orgs, no fake records, no credential/payment collection.

## Troubleshooting

- No link / local HTML only: artifacts not enabled for the session. `Artifacts need a claude.ai login` -> `/login`.
- Empty live section: viewer hasn't connected the connector (`claude.ai/customize/connectors`), declined (reload), org disabled **Enable artifact connectors**, or wrong tool names (fix and republish).
- Fonts look wrong: Google Fonts blocked on the network; fallback stack takes over.
- Publish refused for encoding: fix the reported line/column (`U+FFFD` or non-UTF-8).

Settings, permissions, sharing, comments, admin controls and version gates: [reference.md](reference.md).
