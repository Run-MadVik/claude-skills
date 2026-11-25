---
name: node-backend
description: Version-gated footguns for Node 22 + TypeScript backends - Express 5, NestJS 11/12, Prisma 6/7, ESM/CJS, tsconfig, unhandled rejections. Use when writing or fixing an Express route, Nest module/DTO/guard, Prisma query or migration, "ERR_REQUIRE_ESM", "route not matching".
paths: ["**/*.ts", "**/*.mts", "**/*.cts", "**/schema.prisma", "**/prisma.config.ts", "**/tsconfig*.json"]
metadata:
  source: https://expressjs.com/en/guide/migrating-5.html
  also: https://docs.nestjs.com/migration-guide https://www.prisma.io/docs/orm/more/upgrade-guides/upgrading-versions/upgrading-to-prisma-7 https://nodejs.org/api/modules.html https://nodejs.org/api/typescript.html https://www.typescriptlang.org/tsconfig/
  verified: 2026-11-25
---

# Node backend (Express 5, NestJS, Prisma)

Check versions first (`package.json`, lockfile). Express 4 vs 5, Nest 11 vs 12 and Prisma 6 vs 7 differ in ways that compile but break at runtime.
Nest details: [nest.md](nest.md). Prisma details: [prisma.md](prisma.md).

## Express 5 (needs Node 18+)
- Async handlers: a rejected promise or `throw` is forwarded to the error handler like `next(err)`. Remove `express-async-errors` and try/catch-only-to-call-next wrappers.
- Path syntax (path-to-regexp v8), applies to `app.use`, `app.METHOD`, `router.*`:
  - Wildcards must be named: `'/*'` is now `'/*splat'`. Use `'/{*splat}'` to also match `/`.
  - Optional `?` is gone: `'/:file.:ext?'` is now `'/:file{.:ext}'`.
  - No regex characters in strings: `'/[a|b]/:id'` becomes `['/a/:id', '/b/:id']`. Escape `()[]?+!` with `\`.
  - Wildcard params arrive as arrays. Unmatched params are omitted, not `''`/`undefined`.
- `req.body` is `undefined` (not `{}`) when no parser ran. Guard before destructuring.
- `req.query` is a read-only getter. The default parser is `"simple"`, so `?a[b]=1` no longer nests. Set `app.set('query parser', 'extended')` if you rely on it.
- `express.urlencoded()` defaults to `extended: false`.
- Removed (now throw): `app.del`, `req.param()`, `res.json(obj, status)`, `res.send(body, status)`, `res.send(<number>)` (use `res.sendStatus`), `res.redirect(url, status)` (now `res.redirect(status, url)`), `res.redirect('back')`, `res.sendfile`.
- `res.status()` accepts only integers 100-999.
- `express.static` `dotfiles` defaults to `"ignore"`, so `/.well-known` 404s unless you mount it with `{ dotfiles: 'allow' }`.

## Process-level errors
- Since Node 15 `--unhandled-rejections` defaults to `throw`: a floating promise rejection crashes the process (exit 1). Add `await`, `void p.catch(log)`, or `return`. Lint with `@typescript-eslint/no-floating-promises`.
- `process.on('uncaughtException')` is for synchronous cleanup and exit only. The Node docs say resuming normal operation afterwards is unsafe. Log, flush, `process.exit(1)`, and let the supervisor restart.
- Call `app.enableShutdownHooks()` (Nest) or handle `SIGTERM` (Express) so in-flight requests drain and `prisma.$disconnect()` runs.

## ESM / CJS
- `require(esm)` works without a flag on Node 22.12+ / 20.19+. It throws `ERR_REQUIRE_ASYNC_MODULE` if the ESM graph has top-level `await`. Use `await import()` then.
- `require()` of ESM returns the namespace: the default export is on `.default`.
- Nest 12 packages and Prisma 7 are ESM-only. A CJS app can still consume them through `require(esm)`. Jest on Node older than 24.9 fails on them with `ERR_REQUIRE_ASYNC_MODULE`, so use Vitest (the Nest 12 ESM default) or Node 24.9+.
- With `"module": "nodenext"`, relative imports need the real extension (`./x.js` from `.ts` source, or `./x.ts` with `rewriteRelativeImportExtensions`).
- `__dirname`/`require` don't exist in ESM. Use `import.meta.dirname` / `import.meta.filename` (Node 20.11+).

## Node native TypeScript (type stripping)
- On by default from Node 22.18 / 23.6. It erases types only. It does not read `tsconfig.json` (no `paths`), refuses files under `node_modules`, and needs explicit `.ts` extensions.
- `enum`, value `namespace`, parameter properties (`constructor(private x: X)`) throw `ERR_UNSUPPORTED_TYPESCRIPT_SYNTAX`. Decorators fail to parse. So **NestJS cannot run under plain type stripping**: build with `tsc`/SWC, or use `tsx`.
- Type-only imports need `import type`, or they fail at runtime. Enforce with `verbatimModuleSyntax`. `erasableSyntaxOnly` (TS 5.8+) flags the unsupported syntax at compile time. Don't enable it in Nest projects.

## tsconfig flags that matter
- `strict` turns on `strictNullChecks`, `noImplicitAny`, `useUnknownInCatchVariables`, `strictPropertyInitialization` and others.
- Not in `strict`, turn on explicitly: `noUncheckedIndexedAccess` (index reads include `undefined`), `exactOptionalPropertyTypes`, `noImplicitOverride`, `verbatimModuleSyntax`, `isolatedModules` (needed by SWC/esbuild/Vitest).
- Nest needs `experimentalDecorators` + `emitDecoratorMetadata`. DI and `ValidationPipe` read the emitted metadata. Without it, injection gets `undefined` and DTOs aren't validated.
- `strictPropertyInitialization` errors on DTO fields. Use `!` (`name!: string`), not by turning the flag off.

## Typing at boundaries
- `req.body`, `JSON.parse`, env and queue payloads are untrusted. Type them `unknown` and parse (zod, class-validator DTO) before use. A TS type annotation is not validation.
- `catch (e)` is `unknown`. Narrow with `instanceof` before reading `.message`.
- Validate env once at boot (zod or `@nestjs/config` schema). Fail fast on a missing var instead of passing `undefined!` around.
