---
name: python-style
description: Google-strict Python style for writing and reviewing .py code - imports, naming, docstrings, exceptions, typing, idioms where Google differs from PEP 8. Use when writing, refactoring or reviewing Python, "clean up this Python", "make this Pythonic", "follow our Python standards".
paths: ["**/*.py", "**/*.pyi"]
metadata:
  source: https://google.github.io/styleguide/pyguide.html
  also: https://peps.python.org/pep-0008/ https://peps.python.org/pep-0257/
  verified: 2026-11-25
---

# Python style (Google strict, pyright, ruff)

Existing file or repo config wins over these rules (Google: "BE CONSISTENT"). Don't restyle code you aren't otherwise changing.

## Where Google differs from PEP 8 (the rules most often gotten wrong)
- Line length **80** (PEP 8 says 79, ruff/Black 88). Exempt: long imports, URLs/paths in comments, pylint/pyright suppression comments.
- `import x` / `from pkg import module` only. Never import a class or function by name, except from `typing`, `collections.abc`, `typing_extensions`. `import y as z` only for standard aliases (`np`, `pd`) or name clashes.
- **No relative imports.** Use the full package path.
- Import groups: `__future__`, stdlib, third-party, first-party. Sorted, one `import` per line.
- Prefer a single `_leading` underscore. Don't use `__mangled` names.
- `@staticmethod` is banned; write a module-level function. `@classmethod` only for named constructors.
- Single-letter names only for `i/j/k` loop counters, `e` in `except`, `f` in `with open`, private type vars (`_T`, `_P`).
- Module and file names are `lower_with_under.py`, never with dashes. Acronyms in CapWords stay all caps (`HTTPServerError`).
- Exception classes end in `Error` and don't stutter (`foo.FooError` is wrong, `foo.Error` is fine).
- One `for` and one optional filter per comprehension. Anything more becomes a loop.
- `if x: y` on one line is allowed only without `else`, and never for `try`.
- `TODO(bug-link-or-date): reason`. Never `TODO(person)`.
- Don't align `=`, `#` or `:` across lines.

## Docstrings
- Always `"""`. The summary is one line of 80 chars or fewer, ending in a period, followed by a blank line.
- Functions use `Args:`, `Returns:` (or `Yields:` for generators), `Raises:`. Write `name: description`, with continuation lines indented 4.
- Don't repeat types already in annotations. Don't document exceptions that only happen on API misuse.
- A tuple return reads "A tuple (a, b), where ...". Don't use NumPy-style named returns.
- A class docstring says what an instance *is* ("A connection to..."), not "Class that...". Public attributes go in `Attributes:`.
- A property docstring reads like an attribute: `"""The Bigtable path."""`, not `"""Returns the path."""`.
- `@override` methods and test methods need no docstring. Never write `"""See base class."""`.

## Exceptions
- Never use bare `except:` or `except Exception`, unless you re-raise, or you're at a thread or program boundary that logs.
- Keep the `try` body to the single risky call. Put the success path in `else:`.
- Use `try` for external state and parse-style APIs (`json.loads`, `int()`, `strptime`, I/O). Don't use it for `KeyError`/`AttributeError`/`IndexError` on your own values; check those instead.
- `raise NewError(...) from err` keeps the cause. `from None` drops it, so copy the useful detail into the message.
- Never `return`, `break` or `continue` inside `finally`. It swallows the in-flight exception.
- Don't use `assert` for validation or control flow; `python -O` strips it. Raise `ValueError` or `TypeError`. `assert` is fine in pytest.
- Error messages must state exactly what failed, include the value (`{x!r}` or `%r`), and be greppable.

## Typing (pyright)
- Annotate every public function. Skip `self`, `cls` and the return type of `__init__`.
- Use `X | None`. A default of `None` doesn't make a parameter Optional: `def f(a: str = None)` is an error.
- Use built-in generics (`list[int]`, `tuple[int, ...]`). Use `collections.abc.Sequence`/`Mapping`/`Iterable` for parameters and concrete types for return values.
- Never use `typing.Text`, `List`, `Dict`, `Tuple` or `Optional` in new code. Don't add `# type:` comments. Bare `Sequence` means `Sequence[Any]`, so always parameterize.
- Type aliases are CapWords, annotated with `TypeAlias` or written with the `type X = ...` statement (3.12+).
- Use `if TYPE_CHECKING:` imports only to break runtime import cycles, and reference those names as strings or with `from __future__ import annotations`.
- Suppress with `# pyright: ignore[ruleName]`, never a bare `# type: ignore`.
- Use Pydantic models or dataclasses at trust boundaries and `TypedDict` internally. Changing a public parameter from `dict` to a model is a breaking change, so flag it.

## Idioms and footguns
- Default arguments: never mutable (`[]`, `{}`), and never call a function or read a flag. Use `None`, then `if b is None: b = []`.
- `x = x or default` is a bug when `0`, `""` or `False` are valid. Use `if x is None`.
- `if not seq:` for emptiness, `is None` for None. Never `== None`, `== True` or `is True`. For NumPy arrays use `.size`.
- Iterate `for k in d` and `for line in f`, not `d.keys()` or `f.readlines()`.
- Build strings in a loop with `"".join(parts)`, never `+=`.
- Logging: `log.info("got %s", x)`, never an f-string, because args are formatted lazily.
- Always pass `encoding="utf-8"` to `open()` in text mode (ruff PLW1514).
- `@property` is only for cheap, trivial access, never I/O. Make a plain attribute public instead of writing a getter and setter.
- `functools.cached_property` has no lock (since 3.12), and `del obj.x` raises if the value was never computed. For thread-safe lazy loading, use a `_x: T | None = None` slot plus a property.
- A lambda only fits on one line. Use `operator.mul` over `lambda a, b: a * b`, and `def` over `f = lambda`.
- Put an executable module's logic in `main()` guarded by `if __name__ == "__main__":`. Nothing runs at import time.
- Mutable module globals are `_private` and need a comment explaining why. Never rely on built-in types being atomic across threads; use `queue.Queue`.
- Avoid metaclasses, import hooks, `__del__` and `getattr` reflection. Stdlib uses of them (`dataclasses`, `enum`, `abc`) are fine.
- Make boolean arguments keyword-only (`def f(x, *, cache: bool = False)`).

## Related
- CLI code: [cli.md](cli.md)
- Lint, format and type-check config: `/python-tooling`
- Tests: the `python-testing` skill
