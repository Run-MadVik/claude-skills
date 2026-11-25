"""kit hook "devserver": deny foreground long-running servers (PreToolUse Bash).

A foreground server never exits, so the Bash call hangs until its timeout and
the output is lost. Allowed when run_in_background is true, the command ends
with `&`, it is wrapped in `timeout`, or it only asks for --help/--version.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

_RUNNERS = {"uv": "run", "poetry": "run", "pipenv": "run", "pdm": "run", "hatch": "run", "uvx": None}
_PKG_SCRIPTS = re.compile(r"^(dev|start|serve|watch)(:.*)?$|^start:dev$")
_AIRFLOW = {"standalone", "webserver", "api-server", "scheduler", "triggerer", "dag-processor"}


def _unwrap(argv):
    """Strip `uv run ...`, `python -m`, `npx` style launchers."""
    while argv:
        name = os.path.basename(argv[0])
        if name in _RUNNERS:
            i = 1
            if _RUNNERS[name]:
                if len(argv) < 2 or argv[1] != _RUNNERS[name]:
                    return argv
                i = 2
            while i < len(argv) and argv[i].startswith("-"):
                i += 2 if argv[i] in ("--with", "--python", "-p", "--env-file", "--package", "--group") else 1
            argv = argv[i:]
        elif re.fullmatch(r"python[\d.]*|py", name):
            if len(argv) > 2 and argv[1] == "-m":
                argv = argv[2:]
            elif len(argv) > 1:
                argv = argv[1:]
            else:
                return argv
        elif name in ("npx", "bunx", "pnpx"):
            argv = argv[1:]
        else:
            return argv
    return argv


def server_name(argv):
    argv = _unwrap(argv)
    if not argv:
        return None
    name, args = os.path.basename(argv[0]), argv[1:]
    if {"--help", "-h", "--version", "-V"} & set(args):
        return None
    if name in ("manage.py", "django-admin", "django") and args[:1] in (["runserver"], ["runserver_plus"]):
        return f"{name} runserver"
    if name in ("uvicorn", "gunicorn", "hypercorn", "granian", "daphne"):
        return name
    if name == "fastapi" and args[:1] in (["dev"], ["run"]):
        return f"fastapi {args[0]}"
    if name in ("npm", "pnpm", "yarn", "bun"):
        script = args[1] if args[:1] == ["run"] and len(args) > 1 else (args[0] if args else "")
        if _PKG_SCRIPTS.match(script):
            return f"{name} {' '.join(args[:2])}".strip()
    if name == "nest" and args[:1] == ["start"] and {"--watch", "-w"} & set(args):
        return "nest start --watch"
    if name == "celery" and {"worker", "beat", "flower"} & set(args) and "--detach" not in args:
        return "celery worker"
    if name == "airflow" and args[:1] and args[0] in _AIRFLOW and not {"-D", "--daemon"} & set(args):
        return f"airflow {args[0]}"
    if name in ("docker", "docker-compose"):
        rest = args[1:] if name == "docker" and args[:1] == ["compose"] else (args if name == "docker-compose" else None)
        if rest is not None and "up" in rest and not {"-d", "--detach", "--wait"} & set(rest):
            return "docker compose up"
    return None


def main(data):
    if data.get("tool_name") != "Bash":
        return
    inp = data.get("tool_input", {}) or {}
    if inp.get("run_in_background") is True:
        return
    for argv, sep in _kit.segments(inp.get("command", "")):
        if sep == "&" or os.path.basename(argv[0]) in ("timeout", "gtimeout"):
            continue
        name = server_name(argv)
        if name:
            _kit.deny(f"kit devserver guard: `{name}` runs in the foreground until killed, so this Bash "
                      "call would hang. Re-run the same command with run_in_background: true and read "
                      "its output later, or add -d/--detach where the tool supports it.")


if __name__ == "__main__":
    _kit.run("devserver", main)
