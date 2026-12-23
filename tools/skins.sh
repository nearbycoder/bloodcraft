#!/usr/bin/env bash
# Every skin in skins/ and the example in docs/SKINS.md must paint without a mistake.
set -u; cd "$(dirname "$0")/.."; r=0; t=$(mktemp); trap 'rm -f "$t"' EXIT
awk '/^    skin saltwidow/{p=1} p&&/^`bcraft/{exit} p{sub(/^    /,"");print}' docs/SKINS.md > "$t"
for f in skins/*.skin "$t"; do .build/bcraft skin check "$f" >/dev/null || { echo "$f does not paint"; r=1; }; done
[ -s "$t" ] || { echo "docs/SKINS.md has no example"; r=1; }
[ $r = 0 ] && echo "ok: skins"; exit $r
