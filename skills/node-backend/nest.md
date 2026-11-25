# NestJS footguns

Sources: https://docs.nestjs.com/v11/migration-guide, https://docs.nestjs.com/techniques/validation, /faq/request-lifecycle, /fundamentals/injection-scopes, /fundamentals/circular-dependency, /middleware, /migration-guide (fetched 2026-11-25).

## Versions
- Nest 11 runs on Express 5, so the Express 5 path rules in SKILL.md apply to `forRoutes()`/`exclude()` too: `'cats/*splat'`, `'cats/{*splat}'`. Use `'cats{/*splat}'` to match `/cats` and its subpaths on both Express and Fastify.
- Nest 12: packages are ESM-only (CJS apps work through `require(esm)`). Running apps needs Node 20.19+ or 22.12+. The CLI needs Node 22.22.3+, 24.15+ or 26+. `@nestjs/schematics` 12 needs TypeScript 6.
- Nest 12: lifecycle hooks (`onModuleInit`, `onApplicationBootstrap`, shutdown hooks) run by component hierarchy level, so code that depended on the old order can break.
- Nest 12: a subclass with its own constructor no longer inherits its parent's `@Optional()` markers. You get `UnknownDependenciesException` where v11 injected `undefined`. 12.1 restores it for subclasses without their own constructor.
- Nest 12: `@nestjs/config` `validationSchema` takes any Standard Schema (zod works). Joi needs v18+, and Joi options move under `validationOptions.libraryOptions`.
- Nest 12: ESM projects default to Vitest, CJS projects to Jest.

## ValidationPipe
- Set it globally: `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true })`.
  - `whitelist` strips properties with no validation decorator. A field with no decorator is silently dropped, even when it's legitimate.
  - `forbidNonWhitelisted` (needs `whitelist`) returns 400 instead of stripping.
  - `transform` turns payloads into DTO class instances and converts primitive params/query to their declared types. Without it, `@Param('id') id: number` is still a string.
- DTOs must be classes. Interfaces and generics emit no metadata, so they are **not validated**. Arrays like `@Body() dtos: CreateDto[]` don't validate their elements. Use `ParseArrayPipe({ items: CreateDto })`.
- Nested objects need `@ValidateNested()` plus `@Type(() => Child)` (class-transformer). Without `@Type`, the child isn't validated.
- Don't return Prisma/ORM entities from controllers. `whitelist` only filters input. Map output to a response DTO, or use `ClassSerializerInterceptor` with `@Exclude()`, so password hashes and tokens don't leak.

## Request lifecycle order
Middleware, then guards, then interceptors (before), then pipes, then the handler, then interceptors (after), then exception filters.
- Guards, interceptors-in and pipes resolve global, then controller, then route. Interceptors-out run in reverse (route first).
- Exception filters resolve **route first, then controller, then global**. The first matching filter wins, and outer filters never see the exception.
- Guards run before interceptors and pipes. A guard reads the raw, untransformed request, so don't expect `ValidationPipe` output in a guard.
- Exceptions thrown in middleware reach only global filters, because no route has been selected yet.
- `APP_GUARD`/`APP_PIPE`/`APP_FILTER` providers can inject dependencies. `app.useGlobalGuards(new X())` cannot.

## DI scopes
- Default is singleton. `Scope.REQUEST` bubbles up: anything that injects a request-scoped provider becomes request-scoped too, up to the controller. That means a new instance per request across the whole chain.
- `Scope.TRANSIENT` does not bubble up. Its singleton consumer stays a singleton.
- For per-request data (user, tenant, trace id), prefer `AsyncLocalStorage` (e.g. nestjs-cls) and keep providers singletons.
- Passport strategies and cron jobs must stay singletons. Don't make them, or anything they inject, request-scoped.
- Inject the request with `@Inject(REQUEST)` from `@nestjs/core` (GraphQL: `CONTEXT`).
- Multi-tenant with few tenants: durable providers (`durable: true` + a `ContextIdStrategy`). The docs warn against this with many tenants.

## Circular dependencies
- Fix the design first: extract the shared logic into a third provider.
- If you must keep the cycle, use `forwardRef(() => X)` on **both** sides (`@Inject(forwardRef(...))` for providers, `imports: [forwardRef(() => M)]` for modules). Instantiation order is then indeterminate, so don't read the other service in a constructor.
- Barrel files (`index.ts`) that re-export modules or providers cause accidental cycles. The symptom is a dependency that is `undefined` at index [n]. Import from the file directly.
- A cycle with a `Scope.REQUEST` provider can resolve to `undefined`.

## Misc
- `ConfigModule.forRoot({ isGlobal: true, validationSchema })`. Read config through `ConfigService`, not `process.env`, in providers.
- Call `app.enableShutdownHooks()`, or `onModuleDestroy`/`beforeApplicationShutdown` never run on SIGTERM.
- `@nestjs/testing`: `overrideProvider(X).useValue(mock)` has to run before `.compile()`.
