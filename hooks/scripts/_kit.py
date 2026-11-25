"""Shared helpers for kit hooks. Stdlib only.

Contract (https://code.claude.com/docs/en/hooks.md): read one JSON object on
stdin, exit 0, print at most one JSON object on stdout. Any internal error
fails open (exit 0, no output) so a hook bug never blocks Claude.
"""

import json
import os
import re
import shlex
import subprocess
import sys

TEMP_ROOTS = ("/tmp", "/private/tmp", "/var/folders", "/private/var/folders")


def disabled(hook_id):
    off = {x.strip().lower() for x in os.environ.get("KIT_HOOKS_OFF", "").split(",")}
    return "all" in off or hook_id in off


def run(hook_id, main):
    """Read stdin, call main(data), fail open on any exception."""
    if disabled(hook_id):
        sys.exit(0)
    try:
        data = json.loads(sys.stdin.read() or "{}")
        main(data)
    except SystemExit:
        raise
    except Exception as err:  # noqa: BLE001 - fail open at the hook boundary.
        print(f"kit {hook_id} hook error (ignored): {err!r}", file=sys.stderr)
    sys.exit(0)


def _emit(obj):
    print(json.dumps(obj))
    sys.exit(0)


def pre_decision(decision, reason, context=None):
    """PreToolUse allow/deny/ask via hookSpecificOutput."""
    out = {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }
    if context:
        out["additionalContext"] = context
    _emit({"hookSpecificOutput": out})


def deny(reason):
    pre_decision("deny", reason)


def ask(reason):
    pre_decision("ask", reason)


def context(event, text):
    """Non-blocking note for Claude (PreToolUse/PostToolUse)."""
    _emit({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text[:9000]}})


def post_block(reason):
    """PostToolUse feedback: reason is shown to Claude next to the tool result."""
    _emit({"decision": "block", "reason": reason[:9000]})


def project_dir(data):
    return os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()


def real(path):
    return os.path.realpath(os.path.expanduser(path))


def is_under(path, root):
    path, root = real(path), real(root)
    return path == root or path.startswith(root.rstrip("/") + "/")


# ---------------------------------------------------------------- shell parsing

_SEPS = {"&&", "||", ";", "|", "&", "|&", "\n", "(", ")", "$", "{", "}", ";;"}
_REDIRECTS = {">", ">>", "<", "<<", "<<<", ">&", "&>", "&>>", "<&", ">|", "<>"}
_PREFIXES = {"sudo", "env", "command", "exec", "nohup", "time", "nice", "xargs", "builtin"}
_HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][\w.-]*)\1[^\n]*\n")


def strip_heredocs(cmd):
    """Drop heredoc bodies so their lines are not parsed as commands."""
    out, pos = [], 0
    for m in _HEREDOC.finditer(cmd):
        if m.start() < pos:
            continue
        out.append(cmd[pos:m.end()])
        end = re.search(rf"^[ \t]*{re.escape(m.group(2))}[ \t]*$", cmd[m.end():], re.M)
        pos = m.end() + end.end() if end else len(cmd)
    out.append(cmd[pos:])
    return "".join(out)


def tokens(cmd):
    lex = shlex.shlex(strip_heredocs(cmd).replace("`", "\n"), posix=True,
                      punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:  # Unbalanced quotes: best effort.
        return cmd.replace("`", " ").split()


def segments(cmd, depth=0):
    """Split a shell command into simple commands.

    Returns a list of (argv, sep_after). Leading VAR=x assignments and wrapper
    prefixes (sudo, env, nohup, ...) are stripped; `bash -c "..."` and
    `eval "..."` are parsed recursively.
    """
    result, cur, skip_next = [], [], False
    for tok in tokens(cmd) + [";"]:
        if skip_next:
            skip_next = False
            continue
        if tok in _REDIRECTS:
            skip_next = True
            continue
        if tok in _SEPS:
            if cur:
                result.append((_strip_prefix(cur), tok))
            elif result and tok == "&":
                result[-1] = (result[-1][0], "&")
            cur = []
            continue
        cur.append(tok)
    expanded = []
    for argv, sep in result:
        if not argv:
            continue
        inner = None
        if depth < 3 and os.path.basename(argv[0]) in ("bash", "sh", "zsh", "dash") and "-c" in argv:
            i = argv.index("-c")
            inner = argv[i + 1] if i + 1 < len(argv) else None
        elif depth < 3 and argv[0] == "eval":
            inner = " ".join(argv[1:])
        if inner:
            expanded.extend(segments(inner, depth + 1))
        else:
            expanded.append((argv, sep))
    return expanded


def _strip_prefix(argv):
    i = 0
    while i < len(argv):
        tok = argv[i]
        if re.match(r"^[A-Za-z_]\w*=", tok):
            i += 1
        elif tok in _PREFIXES:
            i += 1
            while i < len(argv) and argv[i].startswith("-"):
                i += 1
        else:
            break
    return argv[i:]


def git_args(argv):
    """For a git argv return (subcommand, args, -C dir or None); else None."""
    if not argv or os.path.basename(argv[0]) != "git":
        return None
    i, cdir = 1, None
    while i < len(argv) and argv[i].startswith("-"):
        if argv[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
            if argv[i] == "-C" and i + 1 < len(argv):
                cdir = argv[i + 1]
            i += 2
        else:
            i += 1
    if i >= len(argv):
        return None
    return argv[i], argv[i + 1:], cdir


def git(cwd, *args, timeout=5):
    proc = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                          timeout=timeout, check=False)
    return proc.stdout if proc.returncode == 0 else None


# ------------------------------------------------------------ pending commit diff

def commit_parts(cmd):
    """Return (commit_args, had_git_add, git_dir) for the first `git commit`."""
    had_add = False
    for argv, _ in segments(cmd):
        parsed = git_args(argv)
        if not parsed:
            continue
        sub, args, cdir = parsed
        if sub == "add":
            had_add = True
        if sub == "commit":
            return args, had_add, cdir
    return None


def _short_flag(args, letter):
    return any(a.startswith("-") and not a.startswith("--") and letter in a[1:] for a in args)


def pending_added_lines(cwd, commit_args, had_add):
    """Yield (path, lineno, text) for lines the commit is about to add.

    Staged diff normally. With `commit -a` or a preceding `git add` in the same
    command, nothing is staged yet, so use the working-tree diff vs HEAD, plus
    untracked files when `git add` ran.
    """
    commit_all = "--all" in commit_args or _short_flag(commit_args, "a")
    diff = None
    if commit_all or had_add:
        diff = git(cwd, "diff", "HEAD", "--no-color", "--no-ext-diff", "-U0")
    if diff is None:
        diff = git(cwd, "diff", "--cached", "--no-color", "--no-ext-diff", "-U0") or ""
    path, lineno = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = None if line[4:] == "/dev/null" else line[6:]
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            lineno = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            yield path, lineno, line[1:]
            lineno += 1
    if had_add:
        others = git(cwd, "ls-files", "--others", "--exclude-standard") or ""
        for rel in others.splitlines()[:200]:
            full = os.path.join(cwd, rel)
            try:
                if os.path.getsize(full) > 512_000:
                    continue
                with open(full, encoding="utf-8") as f:
                    for n, text in enumerate(f, 1):
                        yield rel, n, text.rstrip("\n")
            except (OSError, UnicodeDecodeError):
                continue


def pending_paths(cwd, commit_args, had_add):
    """Paths the commit would include (names only, cheap)."""
    commit_all = "--all" in commit_args or _short_flag(commit_args, "a")
    names = git(cwd, "diff", "--cached", "--name-only") or ""
    if commit_all or had_add:
        names += git(cwd, "diff", "HEAD", "--name-only") or ""
    if had_add:
        names += git(cwd, "ls-files", "--others", "--exclude-standard") or ""
    return set(names.split())


# --------------------------------------------------------------------- secrets

_ENV_OK_SUFFIX = {"example", "sample", "template", "dist", "defaults"}


def is_env_file(path):
    name = os.path.basename(path.replace("\\", "/"))
    if not re.fullmatch(r"\.env(\.[\w-]+)*", name):
        return False
    return not (set(name.split(".")[2:]) & _ENV_OK_SUFFIX)


def _mixed(token):
    return (re.search(r"\d", token) and re.search(r"[a-z]", token)
            and re.search(r"[A-Z]", token))


SECRET_PATTERNS = [
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), None),
    ("private key block", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"), None),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})\b"), None),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), None),
    ("OpenAI API key", re.compile(r"\bsk-(?!ant-)(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}"), _mixed),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), None),
    ("hardcoded password", re.compile(
        r"(?i)\b(?:password|passwd|secret_key|client_secret)\b[\"']?\s*[:=]\s*[\"']([^\"'\s]{16,})[\"']"),
     lambda v: not re.search(r"(?i)example|sample|dummy|test|fake|changeme|placeholder|your|xxx|\*\*|\$\{|<|insecure", v)),
]


def is_test_path(path):
    p = path.replace("\\", "/")
    return bool(re.search(r"(^|/)(tests?|__tests__|spec|fixtures|testdata)/|(^|/)test_[^/]*$|_test\.[^/]+$"
                          r"|\.(test|spec)\.[jt]sx?$|(^|/)conftest\.py$|(^|/)factories\.py$", p))


def find_secrets(text, path=""):
    """Return names of high-confidence secret patterns found in text."""
    hits = []
    for name, pat, check in SECRET_PATTERNS:
        if name == "hardcoded password" and is_test_path(path):
            continue
        for m in pat.finditer(text):
            value = m.group(m.lastindex or 0)
            if "EXAMPLE" in value.upper() and name != "private key block":
                continue
            if check is None or check(value):
                hits.append(name)
                break
    return hits
