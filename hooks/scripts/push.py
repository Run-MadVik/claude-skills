"""kit hook "push": route every `git push` to the user's permission prompt (PreToolUse Bash)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402


def main(data):
    if data.get("tool_name") != "Bash":
        return
    for argv, _ in _kit.segments(data.get("tool_input", {}).get("command", "")):
        parsed = _kit.git_args(argv)
        if parsed and parsed[0] == "push" and not {"--dry-run", "-n"} & set(parsed[1]):
            target = " ".join(a for a in parsed[1] if not a.startswith("-")) or "the default remote"
            _kit.ask(f"kit push guard: confirm `git push` to {target}. Pushing publishes commits to a shared remote.")


if __name__ == "__main__":
    _kit.run("push", main)
