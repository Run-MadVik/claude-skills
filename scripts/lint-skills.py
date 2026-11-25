#!/usr/bin/env python3
"""Lint Claude Code skills: frontmatter, size, links, and known footguns.

Usage:
  scripts/lint-skills.py [skills_dir_or_skill_dir ...]   (default: ./skills)
Exit code: 0 = clean or warnings only, 1 = at least one error.
Stdlib only; uses PyYAML if installed for exact YAML parsing.
"""
import datetime as dt
import pathlib
import re
import sys

KNOWN_KEYS = {
    "name", "description", "when_to_use", "argument-hint", "arguments",
    "disable-model-invocation", "user-invocable", "allowed-tools",
    "disallowed-tools", "model", "effort", "context", "agent", "background",
    "hooks", "paths", "shell", "metadata", "license", "compatibility",
}
RESERVED = {"synced"}
DESC_WARN, DESC_MAX = 300, 1536
LINES_WARN, LINES_MAX = 200, 500
STALE_DAYS = 90
EVERY_SESSION = re.compile(r"\b(every session|any (coding )?task|all tasks|always use)\b", re.I)


def parse_frontmatter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return None, None, "frontmatter must start on line 1 with ---"
    raw = m.group(1)
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(raw) or {}
        if not isinstance(data, dict):
            return None, m.end(), "frontmatter is not a mapping"
        return data, m.end(), None
    except ImportError:
        data, parent = {}, None
        for line in raw.splitlines():
            if re.match(r"^[A-Za-z_-]+:", line):
                k, _, v = line.partition(":")
                k, v = k.strip(), v.strip().strip('"').strip("'")
                data[k] = v if v else {}
                parent = k if not v else None
            elif parent and re.match(r"^\s+[A-Za-z_-]+:", line):
                k, _, v = line.strip().partition(":")
                data[parent][k.strip()] = v.strip().strip('"').strip("'")
        return data, m.end(), None
    except Exception as e:  # yaml error
        return None, m.end(), f"YAML parse error: {e}"


def strip_code(body):
    body = re.sub(r"```.*?```", "", body, flags=re.S)
    return re.sub(r"``[^`]*``|`[^`]*`", "", body)


def lint_skill(d: pathlib.Path):
    errs, warns = [], []
    f = d / "SKILL.md"
    if not f.exists():
        return [f"{d.name}: no SKILL.md"], []
    text = f.read_text(encoding="utf-8")
    fm, end, err = parse_frontmatter(text)
    if err:
        return [f"{d.name}: {err}"], []
    body = text[end:]
    name = str(fm.get("name", d.name))
    desc = str(fm.get("description", "") or "")
    wtu = str(fm.get("when_to_use", "") or "")

    if name != d.name:
        warns.append(f"name '{name}' differs from folder '{d.name}'")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        warns.append(f"name '{name}' is not lowercase-hyphenated")
    # Characters Claude Code refuses in a name (skills.md): the name won't show or invoke.
    if re.search(r"[<>\x00-\x1f\x7f​-‏‪-‮⁦-⁩-]|\s\s|^\s|\s$|[^\S ]", name):
        errs.append(f"name '{name}' has characters Claude Code refuses (<, >, control, zero-width, bidi, odd blanks)")
    if name.lower() in RESERVED or name.startswith("anthropic-skills"):
        errs.append(f"name '{name}' is reserved and will not load")
    for k in fm:
        if k not in KNOWN_KEYS:
            warns.append(f"unknown frontmatter key '{k}' (ignored by Claude Code)")
    if not desc:
        errs.append("missing description")
    if "<" in desc or ">" in desc:
        errs.append("description contains < or >")
    total = len(desc) + len(wtu)
    if total > DESC_MAX:
        errs.append(f"description+when_to_use {total} chars > {DESC_MAX} (truncated in listing)")
    elif total > DESC_WARN:
        warns.append(f"description {total} chars (aim <= {DESC_WARN})")
    if EVERY_SESSION.search(desc) and not fm.get("disable-model-invocation"):
        warns.append("description says it applies to every session/any task: it will load almost always")

    n = text.count("\n") + 1
    if n > LINES_MAX:
        errs.append(f"SKILL.md {n} lines > {LINES_MAX}")
    elif n > LINES_WARN:
        warns.append(f"SKILL.md {n} lines (aim <= {LINES_WARN})")

    for target in re.findall(r"\]\(([^)\s#]+)(?:#[^)]*)?\)", strip_code(body)):
        if not re.match(r"[a-z]+://", target) and not (d / target).exists():
            errs.append(f"broken link: {target}")

    # Dynamic-context commands run at invocation; a non-zero exit aborts the skill.
    for line in body.splitlines():
        for m in re.finditer(r"(?:^|(?<=\s))!`([^`]+)`", line):
            cmd = m.group(1)
            if "|| true" not in cmd:
                warns.append(f"!`{cmd}` has no '|| true': a non-zero exit aborts the whole skill")
            if cmd.strip() in {"cmd", "command", "..."}:
                errs.append(f"!`{cmd}` looks like a documentation example but will execute")
    if re.search(r"/Users/[^/\s]+/|/home/[^/\s]+/|C:\\\\Users\\\\", text):
        warns.append("hardcoded home path: breaks on other machines/users")

    meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
    verified = meta.get("verified")
    if verified:
        try:
            age = (dt.date.today() - dt.date.fromisoformat(str(verified))).days
            if age > STALE_DAYS:
                warns.append(f"metadata.verified is {age} days old: re-check against docs")
        except ValueError:
            warns.append(f"metadata.verified '{verified}' is not YYYY-MM-DD")
    else:
        warns.append("no metadata.verified date: add one so stale facts are visible")

    return [f"{d.name}: {e}" for e in errs], [f"{d.name}: {w}" for w in warns]


def main(argv):
    roots = [pathlib.Path(a) for a in argv] or [pathlib.Path("skills")]
    dirs = []
    for r in roots:
        if (r / "SKILL.md").exists():
            dirs.append(r)
        elif r.is_dir():
            dirs += sorted(p for p in r.iterdir() if p.is_dir() and not p.name.startswith("."))
    all_e, all_w = [], []
    for d in dirs:
        e, w = lint_skill(d)
        all_e += e
        all_w += w
    for w in all_w:
        print(f"warn  {w}")
    for e in all_e:
        print(f"ERROR {e}", file=sys.stderr)
    print(f"{len(dirs)} skills, {len(all_e)} errors, {len(all_w)} warnings")
    return 1 if all_e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
