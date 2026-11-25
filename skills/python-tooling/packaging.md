# Python packaging

- Layout: `src/<pkg>/` with an empty `src/<pkg>/py.typed` marker (PEP 561), plus `tests/` beside `src/`. Only `pyproject.toml`, never `setup.py` or `setup.cfg`.
- Build backend: keep the repo's choice. For a new project, `uv init --lib` (uses `uv_build`), or hatchling.
- Hatchling needs `[tool.hatch.metadata] allow-direct-references = true` for direct-URL dependencies.
- Version: one source. Read it at runtime with `importlib.metadata.version("pkg")`, never a hand-synced `__version__`.
- Never ship both `pkg/foo.py` and `pkg/foo/`, because one shadows the other.
- Build and check: `uv build`, then `uvx twine check dist/*`.
- Verify the wheel contents with `uv run python -m zipfile -l dist/*.whl`. All subpackages and data files must be listed.
- Then install the wheel into a clean venv outside the repo and import a real submodule symbol. A passing in-repo test suite doesn't prove the wheel works. `uv pip install --dry-run` is not a packaging check.
- Publish from CI with PyPI Trusted Publishing (OIDC). Don't store an API token. Use `uv publish` or `pypa/gh-action-pypi-publish`.
- Optional features go in `[project.optional-dependencies]` extras. Import those deps lazily inside the function that needs them, and raise an `ImportError` naming the extra (`pip install pkg[extra]`).
