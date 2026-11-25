#!/bin/sh
# Symlink every skills/<name>/ into ~/.claude/skills/<name> (global scope).
set -e
src="$(cd "$(dirname "$0")/skills" && pwd)"
dest="$HOME/.claude/skills"
mkdir -p "$dest"
for d in "$src"/*/; do
  name="$(basename "$d")"
  target="$dest/$name"
  if [ -e "$target" ] && [ ! -L "$target" ]; then
    echo "skip $name: $target exists and is not a symlink"
    continue
  fi
  ln -sfn "$src/$name" "$target"
  echo "linked $name"
done
