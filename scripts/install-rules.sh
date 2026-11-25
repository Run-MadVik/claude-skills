#!/bin/sh
# Symlink rules/*.md into the user rules dir as kit-<name>.md and prune dangling kit-* links.
# Idempotent. Plugins have no rules component, so kit rules are installed this way.
set -eu

src_dir=$(cd "$(dirname "$0")/../rules" && pwd)
dest_dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/rules"
mkdir -p "$dest_dir"

for src in "$src_dir"/*.md; do
  [ -e "$src" ] || continue
  dest="$dest_dir/kit-$(basename "$src")"
  if [ -e "$dest" ] && [ ! -L "$dest" ]; then
    echo "skip: $dest exists and is not a symlink" >&2
    continue
  fi
  ln -sfn "$src" "$dest"
  echo "linked: $dest -> $src"
done

for link in "$dest_dir"/kit-*.md; do
  if [ -L "$link" ] && [ ! -e "$link" ]; then
    rm -f "$link"
    echo "pruned: $link"
  fi
done
