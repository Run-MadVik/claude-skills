"""kit hook "commit-hygiene": non-blocking warnings on `git commit` (PreToolUse Bash).

Warns about debug leftovers in added non-test lines and non-Conventional-Commits
subjects. Never blocks.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

_PY_DEBUG = re.compile(r"^\s*(?:print\(|breakpoint\(\)|import i?pdb\b|from i?pdb import|.*\bi?pdb\.set_trace\()")
_JS_DEBUG = re.compile(r"^\s*(?:console\.log\(|debugger;?\s*$)|[;{]\s*console\.log\(")
_JS_EXT = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts")
_CC = re.compile(r"^(?:[a-z]+(?:\([^)]+\))?!?: \S|(?:fixup|squash|amend)! |Merge |Revert \")")
_HEREDOC_MSG = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\s*$", re.S | re.M)


def commit_message(toks, cmd):
    """Return the -m subject line, or None when absent or not statically known."""
    for i, tok in enumerate(toks):
        msg = None
        if tok in ("-m", "--message") or re.fullmatch(r"-[a-zA-Z]*m", tok):
            msg = toks[i + 1] if i + 1 < len(toks) else None
        elif tok.startswith("--message="):
            msg = tok.split("=", 1)[1]
        if msg is None:
            continue
        if msg.lstrip().startswith("$("):
            body = _HEREDOC_MSG.search(cmd)
            msg = body.group(2) if body else None
        if msg is None or "$(" in msg or "`" in msg:
            return None
        lines = [ln for ln in msg.splitlines() if ln.strip()]
        return lines[0].strip() if lines else None
    return None


def main(data):
    if data.get("tool_name") != "Bash":
        return
    cmd = data.get("tool_input", {}).get("command", "")
    parts = _kit.commit_parts(cmd)
    if not parts:
        return
    args, had_add, cdir = parts
    cwd = data.get("cwd") or os.getcwd()
    repo = os.path.join(cwd, cdir) if cdir else cwd
    notes, hits = [], []
    for path, lineno, text in _kit.pending_added_lines(repo, args, had_add):
        if _kit.is_test_path(path):
            continue
        if (path.endswith(".py") and _PY_DEBUG.search(text)) or (path.endswith(_JS_EXT) and _JS_DEBUG.search(text)):
            hits.append(f"{path}:{lineno}: {text.strip()[:80]}")
    if hits:
        more = f" (+{len(hits) - 10} more)" if len(hits) > 10 else ""
        notes.append("Debug leftovers in the commit (print/breakpoint/pdb/console.log/debugger): "
                     + "; ".join(hits[:10]) + more + ". Remove them unless they are intentional output.")
    subject = commit_message(args, cmd)
    if subject and not _CC.match(subject):
        notes.append(f"Commit subject {subject!r} is not Conventional Commits "
                     "(`type(scope)!: description`, e.g. `fix(api): handle empty token`).")
    if notes:
        _kit.context("PreToolUse", "kit commit-hygiene: " + " ".join(notes))


if __name__ == "__main__":
    _kit.run("commit-hygiene", main)
