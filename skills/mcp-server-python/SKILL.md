---
name: mcp-server-python
description: Builds MCP servers with the official Python SDK v2 (MCPServer, formerly FastMCP) - tools, resources, prompts, Context, lifespan, structured output, errors, stdio vs Streamable HTTP, auth, testing. Use when "build an MCP server", "FastMCP", "expose this as MCP tools", "MCP server breaks on stdio".
paths: ["**/*mcp*.py", "**/mcp/**/*.py"]
metadata:
  source: https://py.sdk.modelcontextprotocol.io/whats-new/
  also: https://github.com/modelcontextprotocol/python-sdk https://py.sdk.modelcontextprotocol.io/servers/handling-errors/ https://py.sdk.modelcontextprotocol.io/servers/structured-output/ https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http
  verified: 2026-11-25
---

# MCP server in Python (SDK v2)

To connect the server to Claude Code, use `/kit:setup-mcp`. For HTTP deploy, auth and the TypeScript diffs, see [reference.md](reference.md).

## Version gate (check first)
- `pip install mcp` installs **2.x** (2.3.0 as of verification). v2 speaks protocol revision **2026-07-28** and still serves 2025-era clients from the same server.
- **`FastMCP` is now `MCPServer`**: `from mcp.server import MCPServer`. The old `mcp.server.fastmcp` import path is **gone**, not deprecated. Other renames: `mcp.server.fastmcp.*` becomes `mcp.server.mcpserver.*`, `ctx.fastmcp` becomes `ctx.mcp_server`, `FastMCPError` becomes `MCPServerError`, and `McpError` becomes `MCPError`. `get_context()` is removed, so declare a `ctx: Context` param instead.
- Wire types are snake_case attributes now (`result.is_error`, `tool.input_schema`, `structured_content`). The JSON on the wire is still camelCase.
- To stay on v1 deliberately, pin `mcp>=1.28,<2` (v1 is in maintenance). If the codebase already has v1 code, don't mix v1 docs or snippets with v2.
- Run `uv add "mcp[cli]"`. The `cli` extra provides `mcp dev`, `mcp run` and `mcp install`.

## Tools, resources, prompts
- `@mcp.tool()`: the function name is the tool name, the docstring is the description, and the type hints are the input schema. Defaults make args optional. Use `Annotated[int, Field(ge=1, le=50, description=...)]` for constraints and `Literal[...]` for enums. A Pydantic model param gives you a structured body. Bad args are rejected **before** your function runs, so don't re-validate the type hints.
- Decorator overrides: `title=` (a display name for UIs) and `annotations=` (`read_only_hint`, `destructive_hint`, `idempotent_hint`, `open_world_hint`). These are **hints, not security**, so never rely on a client honoring them.
- `async def` for I/O. In v2 a plain `def` handler runs **on a worker thread** (it was on the event loop in v1). That breaks thread-affine code such as some DB sessions and thread-locals.
- `@mcp.resource("books://{title}")`: v2 templates are real **RFC 6570** (`{+path}`, `{?q}`) with exact matching, and path traversal in extracted values is rejected by default. A template that is too strict fails at decoration time.
- `@mcp.prompt()` is for reusable templates the host surfaces to the user. Use tools for model actions and resources for read-only data the host or user attaches.

## Structured output
- **The return annotation is the output schema** (`output_schema` in `tools/list`). Every result has `content` (text **the model reads**) and `structured_content` (data for the client app).
- Scalars, `list[...]`, tuples, sets and unions are wrapped as `{"result": ...}`. BaseModel, TypedDict, dataclass and `dict[str, X]` are not wrapped.
- The return value is **validated against the schema** before it leaves the server, and a mismatch becomes a tool error. If upstream data drifts, you'll see it here.
- Footguns: a class whose attributes are set only in `__init__` (no class-level annotations) silently goes **unstructured**. A bare `list`/`tuple` opts out, so write `list[str]`. `structured_output=False` makes a tool text-only, and `structured_output=True` makes a missing schema an import-time error.

## Errors: pick by "could a smarter model have avoided this?"
- Yes: raise **`ToolError`** (`mcp.server.mcpserver.exceptions`). The result has `is_error=True`, the model reads your message and can retry, and the server logs one INFO line.
- No (missing capability, bad server state): raise **`MCPError(code, message, data)`** (`from mcp import MCPError`, codes in `mcp.types`, e.g. `INVALID_PARAMS`). The whole request fails as JSON-RPC, and the **model sees nothing**.
- Any other exception: `is_error=True` with only `Error executing tool <name>`. The model gets no detail, and the traceback goes to your log at ERROR. So a `ValueError("bad date format")` you meant for the model is **lost**. Raise `ToolError` instead.
- For resources, use `ResourceNotFoundError` (giving `-32602` with the URI in `data`) or `ResourceError` (`-32603`). Resources have no `is_error` path.

## Context and lifespan
- Add `ctx: Context` to any handler (the parameter name is irrelevant). It is **invisible to the model**. It provides `ctx.request_id`, `await ctx.report_progress(p, total, msg)`, `await ctx.read_resource(uri)`, `ctx.headers` (`None` on stdio), and `ctx.request_context.lifespan_context`.
- `ctx.headers` is client-supplied input. It's fine for a locale. **Never** use it as an identity. Use `get_access_token()` (see reference.md).
- Lifespan: pass `lifespan=` an `@asynccontextmanager` that yields one object (a dataclass of your pools), and type it as `Context[AppContext]` for autocomplete. In v2, **Streamable HTTP runs the lifespan once at startup**, shared by all sessions (in v1 it ran per session). Put per-connection resources in the handler, not the lifespan.
- In v2, getting user input mid-call (on a 2026-07-28 connection there's no server-to-client back channel) means `ctx.elicit()` and sampling raise `NoBackChannelError`. Annotate a param with `Resolve(fn)` returning `Elicit(...)` instead. It works for both eras. Roots, sampling and MCP-level logging (`ctx.info()`) are **deprecated** and emit `MCPDeprecationWarning`.

## Transports and logging
- **stdio** (a local subprocess, the default for Claude Code and Desktop): stdout **is the wire**. The spec says the server MUST NOT write non-MCP bytes to stdout. Never `print()`. Use `logging.getLogger(__name__)`, which goes to stderr. `MCPServer(..., log_level="DEBUG")` calls `basicConfig` on the **root** logger. v2 diverts *flushed* stray stdout to stderr, but an unflushed `print` can still corrupt the stream at exit. Libraries that print banners or progress bars break the stream too.
- **Streamable HTTP**: `mcp.run(transport="streamable-http", port=3001)` serves `http://127.0.0.1:<port>/mcp` (the defaults are host `127.0.0.1`, port 8000, path `/mcp`). Transport options go to `run()` or the app builder. `MCPServer("x", port=9000)` is a `TypeError` in v2, and `mount_path` is removed. SSE is superseded. Use it only for legacy clients.
- Both transports share the same server code. Choose stdio for local single-user tools, HTTP for remote, shared or multi-user servers.

## Testing
- Use in-memory tests with no transport: `async with Client(mcp, raise_exceptions=True) as c: await c.call_tool("add", {"a": 1, "b": 2})` with `@pytest.mark.anyio`. `raise_exceptions=True` shows you real errors from outside the tool body, which would otherwise be sanitized to "Internal server error". Tool exceptions still come back as `is_error=True` either way.
- In tests, `Client(mcp)` negotiates **2026-07-28** by default, so a tool using `ctx.elicit()` fails there. Move to `Resolve(...)` or pass `mode="legacy"`.
- For interactive checks, `uv run mcp dev server.py` opens the **MCP Inspector** (it needs `npx`). Run it standalone with `npx @modelcontextprotocol/inspector` (with `--cli` for scripted checks).
- Before shipping, check `tools/list` in the Inspector. Every description should read well to a model, and no param should leak an internal name.
