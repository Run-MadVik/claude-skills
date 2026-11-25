# Python security tooling

- Ruff `S` (bandit rules) is already in the lint config. Run full bandit only for a security review: `uvx bandit -r src/ -ll`. Skip B101 (`assert`), excluding `tests/`, `docs/` and `.venv/`.
- Dependency CVEs: `uvx pip-audit`, run in CI and weekly on a schedule. Enable Dependabot or Renovate for `uv.lock`.
- Secrets: `uvx detect-secrets scan > .secrets.baseline`, then add the `detect-secrets` pre-commit hook with `--baseline .secrets.baseline`.
- Supply-chain cooldown: don't resolve brand-new releases.
  - uv: `[tool.uv] exclude-newer = "7 days"`. It also accepts ISO `P7D` or an RFC 3339 timestamp. Calendar units (months, years) are rejected. Exempt one package with `exclude-newer-package = { pkg = false }`.
  - pip: `--uploaded-prior-to=P7D` or the env var `PIP_UPLOADED_PRIOR_TO=P7D`.
- Commit `uv.lock`. In CI run `uv sync --locked`, which fails if the lock is stale instead of silently re-resolving.
- Never `pickle.load`, `yaml.load` (use `yaml.safe_load`), `eval` or `exec` untrusted input. `subprocess` takes a list of args, never `shell=True` with interpolated strings.
- Use `secrets` for tokens, never `random`. Compare digests with `hmac.compare_digest`.
- Pretty-traceback libraries: `rich.traceback.install(show_locals=False)`, because locals leak secrets into logs.
