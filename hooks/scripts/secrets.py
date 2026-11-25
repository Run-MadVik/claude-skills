"""kit hook "secrets": keep .env files and live credentials out of context and commits.

PreToolUse on Read/Grep/Edit/Write/MultiEdit/Bash.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

ENV_MSG = ("kit secrets guard: {what} touches {path}, which holds real secrets. Use .env.example "
           "for the variable names; if you need a value, ask the user. Do not work around this guard.")


_NO_READ = {"echo", "printf", "ls"}  # Name the file without printing it.
_GIT_NO_READ = {"rm", "check-ignore", "ls-files"}


def check_bash(cmd, cwd):
    for argv, _ in _kit.segments(cmd):
        git = _kit.git_args(argv)
        if os.path.basename(argv[0]) in _NO_READ or (git and git[0] in _GIT_NO_READ):
            continue
        for prev, tok in zip(argv, argv[1:]):
            if prev != "--env-file" and _kit.is_env_file(tok):  # --env-file: consumed, not printed.
                _kit.deny(ENV_MSG.format(what="this command", path=tok))
    parts = _kit.commit_parts(cmd)
    if not parts:
        return
    args, had_add, cdir = parts
    repo = os.path.join(cwd, cdir) if cdir else cwd
    env_files = sorted(p for p in _kit.pending_paths(repo, args, had_add) if _kit.is_env_file(p))
    if env_files:
        _kit.deny(f"kit secrets guard: the commit would include {', '.join(env_files)}. "
                  "Unstage it (`git rm --cached <file>`), add it to .gitignore, and tell the user.")
    hits = []
    for path, lineno, text in _kit.pending_added_lines(repo, args, had_add):
        for name in _kit.find_secrets(text, path):
            hits.append(f"{path}:{lineno} ({name})")
            if len(hits) >= 10:
                break
    if hits:
        _kit.deny("kit secrets guard: the commit adds what look like live credentials: "
                  + "; ".join(hits) + ". Move them to environment variables, unstage, and tell "
                  "the user the key may need rotating. Do not print the values.")


def main(data):
    tool = data.get("tool_name", "")
    inp = data.get("tool_input", {}) or {}
    if tool == "Bash":
        check_bash(inp.get("command", ""), data.get("cwd") or os.getcwd())
        return
    path = inp.get("file_path") or inp.get("path") or ""
    if path and _kit.is_env_file(path):
        _kit.deny(ENV_MSG.format(what=tool, path=path))
    if tool in ("Write", "Edit", "MultiEdit"):
        texts = [inp.get("content", ""), inp.get("new_string", "")]
        texts += [e.get("new_string", "") for e in inp.get("edits", []) or []]
        hits = sorted({h for t in texts if t for h in _kit.find_secrets(t, path)})
        if hits:
            _kit.deny(f"kit secrets guard: the new content for {path} contains a {', '.join(hits)}. "
                      "Read it from an environment variable or settings instead of hardcoding it.")


if __name__ == "__main__":
    _kit.run("secrets", main)
