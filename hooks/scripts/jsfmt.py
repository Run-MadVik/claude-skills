"""kit hook "jsfmt": prettier --write + eslint --fix on an edited JS/TS file (PostToolUse).

Only uses binaries already in node_modules/.bin next to a matching config.
Never downloads (no npx).
"""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
PRETTIER_CFG = [".prettierrc", ".prettierrc.json", ".prettierrc.yml", ".prettierrc.yaml",
                ".prettierrc.json5", ".prettierrc.toml"] + [
    f"{base}.{ext}" for base in (".prettierrc", "prettier.config") for ext in ("js", "mjs", "cjs", "ts", "mts", "cts")]
ESLINT_CFG = [f"eslint.config.{ext}" for ext in ("js", "mjs", "cjs", "ts", "mts", "cts")] + [
    ".eslintrc", ".eslintrc.js", ".eslintrc.cjs", ".eslintrc.json", ".eslintrc.yml", ".eslintrc.yaml"]
TIMEOUT = 25


def _pkg_key(d, key):
    try:
        with open(os.path.join(d, "package.json"), encoding="utf-8") as f:
            return key in json.load(f)
    except (OSError, ValueError):
        return False


def locate(path, project):
    """Walk up from the file: first node_modules/.bin per tool, and whether a config exists."""
    found = {"prettier": None, "eslint": None}
    cfg = {"prettier": False, "eslint": False}
    d = os.path.dirname(os.path.abspath(path))
    stop = _kit.real(project)
    while True:
        for tool in found:
            binp = os.path.join(d, "node_modules", ".bin", tool)
            if found[tool] is None and os.access(binp, os.X_OK):
                found[tool] = (binp, d)
        cfg["prettier"] |= any(os.path.exists(os.path.join(d, c)) for c in PRETTIER_CFG) or _pkg_key(d, "prettier")
        cfg["eslint"] |= any(os.path.exists(os.path.join(d, c)) for c in ESLINT_CFG) or _pkg_key(d, "eslintConfig")
        parent = os.path.dirname(d)
        if _kit.real(d) == stop or parent == d:
            break
        d = parent
    return {t: found[t] for t in found if found[t] and cfg[t]}


def main(data):
    path = (data.get("tool_input", {}) or {}).get("file_path", "")
    if not path.endswith(EXTS) or not os.path.isfile(path) or "/node_modules/" in path:
        return
    tools = locate(path, _kit.project_dir(data))
    if "prettier" in tools:
        binp, root = tools["prettier"]
        subprocess.run([binp, "--write", path], capture_output=True,
                       cwd=root, timeout=TIMEOUT, check=False)
    if "eslint" in tools:
        binp, root = tools["eslint"]
        res = subprocess.run([binp, "--fix", path], capture_output=True, text=True,
                             cwd=root, timeout=TIMEOUT, check=False)
        if res.returncode == 1 and res.stdout.strip():  # 1 = lint errors left; 2 = config crash.
            _kit.post_block(f"kit jsfmt: eslint errors remain in {os.path.basename(path)} after "
                            f"--fix. Fix them:\n{res.stdout.strip()[:4000]}")


if __name__ == "__main__":
    _kit.run("jsfmt", main)
