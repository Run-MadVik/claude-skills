"""kit hook "docsprawl": nudge when Claude creates a stray .md/.txt file (PreToolUse Write).

Non-blocking: adds context only, and only for new files inside the project.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

_DOC_DIRS = {"docs", "doc", ".claude", "skills", "agents", "rules", ".github", "commands",
             "tests", "test", "fixtures", "testdata"}
_KNOWN = re.compile(r"(?i)^(readme|changelog|contributing|license|claude|agents|skill|security|"
                    r"code_of_conduct|notice|authors|history|requirements.*|constraints.*|robots|llms)$")


def main(data):
    if data.get("tool_name") != "Write":
        return
    path = (data.get("tool_input", {}) or {}).get("file_path", "").replace("\\", "/")
    stem, ext = os.path.splitext(os.path.basename(path))
    if ext.lower() not in (".md", ".txt") or os.path.exists(path) or _KNOWN.match(stem):
        return
    project = _kit.project_dir(data)
    if not _kit.is_under(path, project):
        return
    rel = os.path.relpath(_kit.real(path), _kit.real(project))
    if set(rel.split(os.sep)[:-1]) & _DOC_DIRS:
        return
    _kit.context("PreToolUse", f"kit docsprawl: {rel} is a new doc file outside docs/. If the user "
                 "did not ask for a file, the content belongs in your reply or an existing doc.")


if __name__ == "__main__":
    _kit.run("docsprawl", main)
