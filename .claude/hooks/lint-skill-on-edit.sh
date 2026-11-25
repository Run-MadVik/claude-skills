#!/bin/bash
# PostToolUse(Edit|Write): lint the skill whose file was just edited.
# Exit 2 sends the lint errors back to Claude so it fixes them in the same turn.
INPUT=$(cat)
FILE=$(jq -r '.tool_input.file_path // empty' <<<"$INPUT")
FILE="${FILE//\\//}"
case "$FILE" in
  */skills/*/*.md) ;;
  *) exit 0 ;;
esac
SKILL_DIR=$(sed -E 's#(.*/skills/[^/]+)/.*#\1#' <<<"$FILE")
OUT=$(python3 "$CLAUDE_PROJECT_DIR/scripts/lint-skills.py" "$SKILL_DIR" 2>&1)
if [ $? -ne 0 ]; then
  echo "$OUT" | grep '^ERROR' >&2
  exit 2
fi
exit 0
