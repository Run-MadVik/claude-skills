"""kit hook "destructive": deny irreversible shell commands (PreToolUse Bash)."""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

ASK = (" This is irreversible. Do not retry it or work around this guard: ask the user, showing "
       "the exact command and why, and let them run or approve it.")
_SQL_DESTROY = re.compile(r"(?i)\b(?:drop\s+(?:database|schema|table)|truncate(?:\s+table)?\s+[\w`\"])")
_PROTECTED_LITERALS = {".", "./", "..", "../", "*", "./*", "/", "/*", "~", "~/", "~/*",
                       "$HOME", "${HOME}", "$HOME/", "${HOME}/", "$HOME/*", "${HOME}/*"}


def _expand(target, cwd):
    target = os.path.expandvars(target)
    if "$" in target:
        return None  # Unknown variable: can't judge, allow.
    return os.path.join(cwd, os.path.expanduser(target))


def check_rm(args, cwd, project, data):
    flags, targets, end = [], [], False
    for a in args:
        if not end and a == "--":
            end = True
        elif not end and a.startswith("-") and a != "-":
            flags.append(a)
        else:
            targets.append(a)
    recursive = any(f == "--recursive" or (not f.startswith("--") and re.search("[rR]", f)) for f in flags)
    if not recursive:
        return None
    safe_roots = list(_kit.TEMP_ROOTS)
    if data.get("scratchpad_dir"):
        safe_roots.append(data["scratchpad_dir"])
    for t in targets:
        if t.rstrip("/") in {x.rstrip("/") for x in _PROTECTED_LITERALS} or t in _PROTECTED_LITERALS:
            return f"`rm -r {t}` would delete a root, home, current or parent directory."
        full = _expand(t, cwd)
        if full is None:
            continue
        glob = re.search(r"[*?\[]", full)
        base = full[:glob.start()].rsplit("/", 1)[0] or "/" if glob else full
        path = _kit.real(base)
        if _kit.is_under(project, path):
            return f"`rm -r {t}` targets the project root or one of its parents ({path})."
        if any(_kit.is_under(path, r) for r in safe_roots) and path.rstrip("/") not in ("/tmp", "/private/tmp"):
            continue
        if not _kit.is_under(path, project):
            return f"`rm -r {t}` deletes {path}, which is outside the project ({project})."
    return None


def _current_branch(cwd):
    out = _kit.git(cwd, "rev-parse", "--abbrev-ref", "HEAD", timeout=2)
    return out.strip() if out else ""


def check_git(sub, args, cwd):
    if sub == "push":
        force = any(a in ("--force", "-f") or a.startswith("--force-with-lease")
                    or (re.fullmatch(r"-[a-zA-Z]+", a) and "f" in a) for a in args)
        delete = "--delete" in args or "-d" in args
        pos = [a for a in args if not a.startswith("-")]
        refs = pos[1:]
        dests = []
        for r in refs:
            plus = r.startswith("+")
            src, _, dst = r.lstrip("+").partition(":")
            dst = (dst or src).removeprefix("refs/heads/")
            if dst == "HEAD":
                dst = _current_branch(cwd)
            if r.lstrip("+").startswith(":"):
                delete = True
            dests.append((dst, plus))
        if not refs and not delete:
            dests = [(_current_branch(cwd), False)]
        for dst, plus in dests:
            if dst in ("main", "master") and (force or plus):
                return f"force-push to {dst} rewrites shared history."
            if dst in ("main", "master") and delete:
                return f"`git push` would delete the remote {dst} branch."
    if sub == "reset" and "--hard" in args:
        return "`git reset --hard` discards uncommitted work."
    if sub == "clean":
        letters = "".join(a[1:] for a in args if re.fullmatch(r"-[a-zA-Z]+", a))
        if ("f" in letters or "--force" in args) and re.search("[xX]", letters):
            return "`git clean -x` deletes ignored files too (.env, .venv, local data)."
    if sub == "checkout" and any(a in (".", "./", ":/", "*") for a in args):
        return "`git checkout -- .` discards every unstaged change."
    if sub == "restore" and any(a in (".", "./", ":/", "*") for a in args):
        if "--staged" not in args or "--worktree" in args or "-W" in args:
            return "`git restore .` discards every unstaged change."
    return None


def check(argv, raw, cwd, project, data):
    name = os.path.basename(argv[0])
    args = argv[1:]
    if name == "rm":
        return check_rm(args, cwd, project, data)
    parsed = _kit.git_args(argv)
    if parsed:
        sub, gargs, cdir = parsed
        return check_git(sub, gargs, os.path.join(cwd, cdir) if cdir else cwd)
    if name in ("mysql", "mariadb", "psql") and _SQL_DESTROY.search(raw):
        return "this runs DROP/TRUNCATE against a database."
    if (name == "mysqladmin" and "drop" in args) or name == "dropdb":
        return "this drops a database."
    if name in ("terraform", "tofu") and ("destroy" in args[:2] or "-destroy" in args):
        return "`terraform destroy` deletes real infrastructure."
    if name == "docker" and args[:2] == ["system", "prune"] and "--volumes" in args:
        return "`docker system prune --volumes` deletes volume data (databases)."
    return None


def main(data):
    if data.get("tool_name") != "Bash":
        return
    raw = data.get("tool_input", {}).get("command", "")
    cwd = data.get("cwd") or os.getcwd()
    project = _kit.project_dir(data)
    for argv, _ in _kit.segments(raw):
        if argv[0] == "cd" and len(argv) > 1:
            target = _expand(argv[1], cwd)
            cwd = target if target else cwd
            continue
        why = check(argv, raw, cwd, project, data)
        if why:
            _kit.deny("kit destructive guard: " + why + ASK)


if __name__ == "__main__":
    _kit.run("destructive", main)
