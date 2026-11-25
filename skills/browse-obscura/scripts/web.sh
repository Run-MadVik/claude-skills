#!/bin/sh
# Thin wrapper over the obscura CLI with sane defaults (quiet, local hosts allowed).
#   web.sh read  URL [markdown|text|links|html|assets|cookies]
#   web.sh eval  URL 'js expression'
#   web.sh shot  URL out.png
#   web.sh raw   URL out-file            # raw bytes: JSON, images, CSS, no JS
#   web.sh batch 'js expression' URL...  # JSON report, one result per URL
set -e
cmd="$1"; [ $# -ge 2 ] && shift || { sed -n '2,7p' "$0" >&2; exit 2; }
o="obscura --allow-private-network"
case "$cmd" in
  read)  $o fetch "$1" -q --dump "${2:-markdown}" ;;
  eval)  $o fetch "$1" -q -e "$2" ;;
  shot)  $o fetch "$1" -q --dump text -s "$2" >/dev/null && echo "$2" ;;
  raw)   $o fetch "$1" -q --dump original -o "$2" && echo "$2" ;;
  batch) js="$1"; shift; $o scrape "$@" -q -e "$js" ;;
  *)     sed -n '2,7p' "$0" >&2; exit 2 ;;
esac
