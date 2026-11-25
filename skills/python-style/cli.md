# Python CLI conventions

- Framework: use whatever the repo already has. For a new CLI, `argparse` if it has zero deps, Click for anything with subcommands, Typer only if the project already depends on it.
- Entry point goes in `pyproject.toml`: `[project.scripts] mytool = "mypkg.cli:main"`. Never use a `bin/` script or `setup.py` `entry_points`.
- `main(argv: Sequence[str] | None = None) -> int`. Parse `argv`, return an exit code, and call `sys.exit(main())` under the `__main__` guard. That way tests can call `main([...])` directly.
- Exit codes: `0` for success, `1` for a runtime failure, `2` for a usage error (argparse and Click already use 2).
- Data goes to stdout and diagnostics go to stderr (`click.echo(..., err=True)`, `print(..., file=sys.stderr)`, logging). Piped output must stay clean.
- Accept `-` as stdin/stdout for file args (`click.File("r")`, `argparse.FileType`, or check `path == "-"`).
- `--help` and `--version` must both work. For the version use `importlib.metadata.version("mypkg")`, never a duplicated constant.
- In Click, raise `click.BadParameter` or `click.UsageError` for bad input. Don't print and exit by hand.
- Don't print tracebacks to users for expected errors: catch the domain error at `main()`, print one line to stderr, return 1. Unexpected errors still raise.
- Keep heavy imports (pandas, torch, cloud SDKs) inside the subcommand that needs them, so `--help` stays fast. Measure with `python -X importtime -m mypkg.cli --help`.
- Tests: `click.testing.CliRunner().invoke(cli, [...], input="...")`, then assert `result.exit_code` and `result.output`. For argparse, call `main([...])` and use `capsys`.
