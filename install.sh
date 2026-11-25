#!/bin/sh
# Install this repo as the "kit" plugin from a local marketplace (loads in place: edits apply next session).
# Also links rules/ into ~/.claude/rules and removes old per-skill symlinks from the pre-plugin layout.
set -e
repo="$(cd "$(dirname "$0")" && pwd)"
dest="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"

if command -v python3 >/dev/null 2>&1; then
  python3 "$repo/scripts/lint-skills.py" "$repo/skills" || { echo "lint failed; fix errors or run with SKIP_LINT=1" >&2; [ -n "$SKIP_LINT" ] || exit 1; }
fi

# Old layout symlinked each skill into ~/.claude/skills; the plugin now provides them (as kit:<name>).
for link in "$dest"/*; do
  [ -L "$link" ] || continue
  case "$(readlink "$link")" in
    "$repo"/skills/*) rm "$link"; echo "unlinked old $(basename "$link")" ;;
  esac
done

claude plugin marketplace add "$repo" >/dev/null 2>&1 || claude plugin marketplace update run-madvik
claude plugin install kit@run-madvik --scope user || true
[ -x "$repo/scripts/install-rules.sh" ] && "$repo/scripts/install-rules.sh"
echo "Done. Restart Claude Code or run /reload-plugins in open sessions."
