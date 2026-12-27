#!/usr/bin/env bash
# Every shader compiles, an edit goes live, a mistake is reported and leaves the last good one on.
set -u; cd "$(dirname "$0")/.."; R=$PWD; T=$(mktemp -d .build/shade.XXXX); T=$R/$T; mkdir -p "$T/plugins"; cp -r shaders "$T/shaders"; export BLOODCRAFT_HOME=$T BLOODCRAFT_SOCKET=$T/s; bad=0
"$R/.build/bloodcraft" --solo --fresh --hidden 200 --size 320,180 --gfx low > "$T/log" 2>&1 & p=$!; trap 'kill $p 2>/dev/null; wait $p 2>/dev/null; rm -r "$T"' EXIT
for _ in $(seq 450); do "$R/.build/bcraft" pos 2>/dev/null | grep -q ^ok && break; sleep 0.1; done
"$R/.build/bcraft" pos 2>/dev/null | grep -q ^ok || { echo "FAIL the game never answered"; exit 1; }
say() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "FAIL $2"; bad=1; fi; }
ask() { "$R/.build/bcraft" "$@" 2>&1; }
for f in shaders/*.glsl; do n=$(basename "$f" .glsl); : > "$T/log"; ask shader "$n" | grep -q "^ok $n" || { say 1 "$n is found"; continue; }; sleep 0.35; grep -q 'shader:\|link:' "$T/log"; say $((1 - $?)) "$n compiles"; done
printf '// t\n//@ knob A 0.5 0 1 x\n//@ picture\nvec3 picture(vec3 c, vec2 q) { return c * A; }\n' > "$T/shaders/t.glsl"; ask shader t > /dev/null; sleep 0.3; ask shader A 7 | grep -q "ok A 1"; say $? "a knob turns and stays in range"
: > "$T/log"; printf '// t\n//@ picture\nvec3 picture(vec3 c, vec2 q) {\n    return c * wrong;\n}\n' > "$T/shaders/t.glsl"; for _ in $(seq 600); do grep -q "0:4\|:4(" "$T/log" && break; sleep 0.1; done; grep -q "0:4\|:4(" "$T/log"; say $? "a mistake is reported on its own line"
: > "$T/log"; printf '// t\n//@ picture\nvec3 picture(vec3 c, vec2 q) { return c.bgr; }\n' > "$T/shaders/t.glsl"; sleep 1.2; grep -q 'shader:\|link:' "$T/log"; say $((1 - $?)) "a fixed file goes live"
ask shader ../log | grep -q ^error; say $? "names can't lead out of the folder"
ask shader off | grep -q "^ok"; say $? "off takes it off"; ask pos | grep -q ^ok; say $? "the game is still running"; exit $bad
