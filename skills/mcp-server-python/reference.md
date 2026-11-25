# MCP Python SDK v2: deploy, auth, TypeScript diffs

Sources (verified 2026-11-25): https://py.sdk.modelcontextprotocol.io/run/deploy/ , /run/asgi/ , /run/authorization/ , https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http , https://github.com/modelcontextprotocol/typescript-sdk

## Streamable HTTP in production
- Spec: servers **MUST** validate `Origin` on every connection and return **403** for an invalid one. When running locally, they **SHOULD** bind to 127.0.0.1, not 0.0.0.0.
- Out of the box, `streamable_http_app()` accepts only localhost Host headers. Behind a real hostname, **every request gets a 421** until you pass an allowlist:
  `TransportSecuritySettings(allowed_hosts=["mcp.example.com", "mcp.example.com:*"], allowed_origins=["https://app.example.com"])` (from `mcp.server.transport_security`), passed as `mcp.streamable_http_app(transport_security=...)`. The entries are exact strings, so list both the bare host and the `:*` form.
- Passing `host="mcp.example.com"` does **not** allowlist that host. It disarms the localhost protection and accepts every Host. Behind a proxy that controls Host, set `enable_dns_rebinding_protection=False` explicitly instead.
- **Mounting in FastAPI/Starlette disables the built-in lifespan.** The host app's lifespan must enter `mcp.session_manager.run()` (use an `AsyncExitStack` for several servers), or the first request fails. `session_manager` exists only after `streamable_http_app()` is called. A `Mount("/", ...)` matches every path, so your own routes must come before it. Use `streamable_http_path="/"` to put the endpoint at the mount prefix.
- Browser clients need CORS: `allow_headers` must cover `Content-Type` and the `Mcp-*` headers, `expose_headers=["Mcp-Session-Id"]`, and methods POST/GET/DELETE. Mirror the origins in `allowed_origins`.
- `@mcp.custom_route()` endpoints (such as `/health`) are **unauthenticated**.
- Scaling: 2026-07-28 clients are stateless, so plain round robin works. 2025-era clients (most clients today) use `Mcp-Session-Id` held in one worker's memory, so they need **sticky sessions**, or a follow-up request gets a 404 "Session not found". With several workers or replicas, pass `RequestStateSecurity(keys=[...])`, because the default multi-round-trip seal key is a random value per process.
- `json_response=True` returns one JSON body per POST. It has no room for mid-request callbacks (`NoBackChannelError`).

## Auth (OAuth 2.1 resource server)
- Your server only **verifies** tokens and never issues them. Implement `TokenVerifier` (`mcp.server.auth.provider`) with one async `verify_token(token) -> AccessToken | None`. Verify the JWT signature or call introspection, and set `AccessToken.resource` from `aud`.
- `MCPServer(..., token_verifier=v, auth=AuthSettings(issuer_url=..., resource_server_url=..., required_scopes=[...], validate_token_resource=True))`. Passing `token_verifier` or `auth` without the other raises `ValueError`. Leaving `validate_token_resource` unset warns and acts as False, which accepts tokens minted for other resources. Set it to True.
- The SDK publishes RFC 9728 metadata at `/.well-known/oauth-protected-resource/...` and returns 401 with `WWW-Authenticate`.
- In a handler, `get_access_token()` (`mcp.server.auth.middleware.auth_context`) returns your `AccessToken` (`client_id`, `scopes`, `subject`, `claims`). Enforce per-tool scopes there. It is always `None` on stdio and in-memory, because auth is an HTTP concern.

## Other v2 behavior changes
- The SDK's HTTP client is `httpx2`, which verifies TLS against the **OS trust store** (truststore), not certifi. Minimal containers or private CAs then fail the handshake. Set `SSL_CERT_FILE`/`SSL_CERT_DIR` or pass `verify=ssl_context`.
- WebSocket transport removed. Experimental Tasks API removed. `ping` removed from the protocol.
- OpenTelemetry server spans are on by default and cost nothing until an exporter is configured.
- `mcp dev` and `mcp install` now pin the spawned env to your installed SDK version.

## TypeScript SDK diffs (v2, `main` branch)
- Packages are split: `@modelcontextprotocol/server`, `@modelcontextprotocol/client`, plus thin adapters `@modelcontextprotocol/node|express|fastify|hono`. v1 was the single `@modelcontextprotocol/sdk` (now on the `v1.x` branch, which gets fixes only).
- `new McpServer({ name, version })`, then `server.registerTool(name, { description, inputSchema: z.object({...}) }, async (args) => ({ content: [...] }))`. The schemas are **Standard Schema** (Zod v4 `import * as z from 'zod/v4'`, Valibot, ArkType).
- stdio: `new StdioServerTransport()` from `@modelcontextprotocol/server/stdio`, then `await server.connect(transport)`. The same stdout rule applies: `console.log` corrupts the wire, so use `console.error`.
- Python infers schemas from type hints. TS needs an explicit schema object for each tool.
