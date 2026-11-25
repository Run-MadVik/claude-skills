#!/bin/sh
# Symlink every skills/<name>/ into ~/.claude/skills/<name> (global scope).
# Lints first, skips reserved names, and prunes links to skills you deleted or renamed.
set -e
repo="$(cd "$(dirname "$0")" && pwd)"
src="$repo/skills"
dest="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
mkdir -p "$dest"

if [ -x "$repo/scripts/lint-skills.py" ] && command -v python3 >/dev/null 2>&1; then
  python3 "$repo/scripts/lint-skills.py" "$src" || { echo "lint failed; fix errors or run with SKIP_LINT=1" >&2; [ -n "$SKIP_LINT" ] || exit 1; }
fi

# Prune dangling links that point into this repo (skill deleted or renamed).
for link in "$dest"/*; do
  [ -L "$link" ] || continue
  case "$(readlink "$link")" in
    "$src"/*) [ -e "$link" ] || { rm "$link"; echo "pruned $(basename "$link")"; } ;;
  esac
done

for d in "$src"/*/; do
  [ -d "$d" ] || continue            # no skills: glob stayed literal
  name="$(basename "$d")"
  case "$name" in
    synced|anthropic-skills*) echo "skip $name: reserved name"; continue ;;
  esac
  [ -f "$d/SKILL.md" ] || { echo "skip $name: no SKILL.md"; continue; }
  target="$dest/$name"
  if [ -e "$target" ] && [ ! -L "$target" ]; then
    echo "skip $name: $target exists and is not a symlink"
    continue
  fi
  if [ -L "$target" ] && [ "$(readlink "$target")" != "$src/$name" ]; then
    echo "relink $name (was -> $(readlink "$target"))"
  fi
  ln -sfn "$src/$name" "$target"
  echo "linked $name"
done
echo "Run /reload-skills in any open Claude Code session."
