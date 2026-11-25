"""kit hook "notify": macOS desktop notification on Stop and Notification. No-op elsewhere."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kit  # noqa: E402

# Text goes in via argv, never spliced into AppleScript source.
SCRIPT = ["-e", "on run argv", "-e", "display notification (item 1 of argv) with title (item 2 of argv)",
          "-e", "end run"]


def main(data):
    if sys.platform != "darwin":
        return
    project = os.path.basename(_kit.project_dir(data).rstrip("/")) or "Claude Code"
    if data.get("hook_event_name") == "Notification":
        body = data.get("message") or "Needs your attention"
    else:
        body = "Finished responding"
    subprocess.run(["osascript", *SCRIPT, body[:200], f"Claude Code: {project}"],
                   capture_output=True, timeout=5, check=False)


if __name__ == "__main__":
    _kit.run("notify", main)
