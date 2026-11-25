---
paths: ["**/*.ts", "**/*.tsx"]
---
# TypeScript / Node (kit)

- Backend TS (Express, NestJS, Prisma, ESM/CJS, tsconfig): load `kit:node-backend` before you write or review code.
- Use the package manager the lockfile names: `pnpm-lock.yaml` means pnpm, `yarn.lock` means yarn, `bun.lock`/`bun.lockb` means bun, `package-lock.json` means npm. Never mix them, and never `npx` a tool that isn't already in `devDependencies` (that downloads unpinned code).
- The kit `jsfmt` hook runs the project's own prettier/eslint after each edit, but only when they're installed and configured. It doesn't type-check, so run the project's `typecheck` script (or `tsc --noEmit`) before you call TS work done.
- The commit-hygiene hook flags `console.log` and `debugger` outside tests. Use the project's logger.
- Start dev servers (`npm run dev`, `nest start --watch`) with `run_in_background: true`. The kit devserver hook denies foreground runs.
- In a non-interactive shell, `prisma migrate dev` exits on a data-loss warning and makes no migration. Ask the user to run it; don't retry it with flags.
