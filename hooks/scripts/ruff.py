"""kit hook "ruff": format + autofix an edited .py file, report what is left (PostToolUse).

Uses the project's ruff only: .venv/bin/ruff, then `uv run --no-sync ruff`
(pyproject.toml + uv on PATH), then ruff on PATH. No ruff -> no-op.
"""

import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

TIMEOUT = 20


def find_ruff(project):
    venv = os.path.join(project, ".venv", "bin", "ruff")
    if os.access(venv, os.X_OK):
        return [venv]
    if shutil.which("uv") and os.path.exists(os.path.join(project, "pyproject.toml")):
        cmd = ["uv", "run", "--no-sync", "ruff"]
        try:
            ok = subprocess.run([*cmd, "--version"], capture_output=True, cwd=project,
                                timeout=10, check=False)
            if ok.returncode == 0:
                return cmd
        except (OSError, subprocess.TimeoutExpired):
            pass
    found = shutil.which("ruff")
    return [found] if found else None


def main(data):
    path = (data.get("tool_input", {}) or {}).get("file_path", "")
    if not path.endswith((".py", ".pyi")) or not os.path.isfile(path):
        return
    project = _kit.project_dir(data)
    ruff = find_ruff(project)
    if not ruff:
        return
    run = lambda *a: subprocess.run([*ruff, *a, path], capture_output=True, text=True,  # noqa: E731
                                    cwd=project, timeout=TIMEOUT, check=False)
    run("format", "--force-exclude", "--quiet")
    res = run("check", "--fix", "--force-exclude", "--output-format", "concise", "--quiet")
    if res.returncode == 1 and res.stdout.strip():
        _kit.post_block(f"kit ruff: formatted {os.path.basename(path)}; these lint errors remain "
                        f"after --fix. Fix them:\n{res.stdout.strip()[:4000]}")


if __name__ == "__main__":
    _kit.run("ruff", main)
