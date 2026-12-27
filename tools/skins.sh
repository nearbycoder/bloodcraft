#!/usr/bin/env bash
# Dressing up from end to end with a stand-in agent, and every skin in skins/ and the example in docs/SKINS.md must paint without a mistake.
set -u; cd "$(dirname "$0")/.."; export PATH="$(tools/blood-bin):$PATH"; r=0; t=$(mktemp); trap 'rm -f "$t" "$t.looks"' EXIT
awk '/^    skin saltwidow/{p=1} p&&/^`bcraft/{exit} p{sub(/^    /,"");print}' docs/SKINS.md > "$t"
for f in skins/*.skin "$t"; do .build/bcraft skin check "$f" >/dev/null || { echo "$f does not paint"; r=1; }; done
[ -s "$t" ] || { echo "docs/SKINS.md has no example"; r=1; }
blood test --engine native looks > "$t.looks" 2>&1 & j=$!
python3 tools/skin_test.py || r=1
wait $j || { grep -v "pass cases" "$t.looks" | tail -20; r=1; }
[ $r = 0 ] && echo "ok: skins"; exit $r
