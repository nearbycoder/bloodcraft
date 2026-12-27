#!/usr/bin/env bash
# A server with no window, an admin and a guest who joined it from elsewhere. The admin adds a weapon,
# changes it while the guest holds it, breaks it, and takes it back; the guest may do none of that.
# With BLOODCRAFT_SERVER=PROGRAM the server is that one, such as .build/bloodcraft-server.
cd "$(dirname "$0")/.."; R=$PWD; T=$(mktemp -d "$R/.build/remote.XXXX"); C=$R/.build/bcraft; B=$R/.build/bloodcraft; bad=0; P=$((20000 + RANDOM % 20000)); K=()
trap 'kill -INT "${K[@]}" 2>/dev/null; wait 2>/dev/null; [ $bad = 0 ] && rm -r "$T"' EXIT
start() { local n=$1; shift; mkdir -p "$T/$n/plugins"; ln -s "$R/sdk" "$T/$n/sdk"; ln -s "$R/docs" "$T/$n/docs"; ( cd "$T/$n"; BLOODCRAFT_HOME=$T/$n BLOODCRAFT_SOCKET=$T/$n/s exec "$@" > "$T/$n/log" 2>&1 ) & K+=($!); }
on() { local n=$1; shift; BLOODCRAFT_HOME=$T/$n BLOODCRAFT_SOCKET=$T/$n/s "$C" "$@" 2>&1; }
until_() { local end=$((SECONDS + 45)); while [ $SECONDS -lt $end ]; do on "$1" $2 | grep -q -- "$3" && return 0; sleep .05; done; return 1; }
want() { if grep -q -- "$2" <<< "$1"; then echo "ok   $3"; else echo "FAIL $3"; echo "     wanted: $2"; echo "     got: $1" | head -12; bad=1; fi; }
blade() { on bo here query registry items | grep -o "{[^{}]*ember_blade[^{}]*}"; }
png() { python3 -c '
import struct, sys, zlib
w, seed, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
def chunk(k, d): return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
rows = b"".join(b"\0" + bytes(v for x in range(w) for v in ((x * 8) % 256, (y * 8 + seed) % 256, 40, 255)) for y in range(w)) if w < 600 else b""
open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, w, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))' "$@"; }
has() { local h=$(sha256sum "$W/${3:-textures/ore.png}" | cut -c1-32); local end=$((SECONDS + 45)); while [ $SECONDS -lt $end ]; do [ -f "$T/$1/.build/assets/$h" ] && { echo "ok   $2"; return; }; sleep .05; done; echo "FAIL $2"; bad=1; }
# One plugin is switched off on the Plugins page; that must not get in the way of `plugin disable`.
mkdir -p "$T/srv/plugins"; echo 'namespace asleep' > "$T/srv/plugins/asleep.blood"; echo asleep > "$T/srv/plugins/.hidden"
start srv ${BLOODCRAFT_SERVER:-"$B" --server --fresh} --port $P --world remote
until_ srv "who" "^ok" || { echo "FAIL the server did not start"; cat "$T/srv/log"; bad=1; exit 1; }
start ada "$B" --join 127.0.0.1:$P --name ada --hidden 230 --size 320,200 --script -
start bo "$B" --join 127.0.0.1:$P --name bo --hidden 230 --size 640,360 --script -
until_ srv who "ada.*bo\|bo.*ada" || { echo "FAIL the players did not get in"; tail -n 3 "$T"/*/log; bad=1; exit 1; }
# The windows open well after the server has let them in.
until_ ada pos "ok x" && until_ bo pos "ok x" || { echo "FAIL the games do not answer"; bad=1; exit 1; }
want "$(on srv role ada admin)" "^ok" "the owner makes ada an admin"

W=$T/ember; mkdir -p "$W/textures" "$W/sounds"; png 32 0 "$W/textures/ore.png"
python3 -c 'import math, struct, sys, wave
w = wave.open(sys.argv[1], "wb"); w.setparams((1, 2, 22050, 0, "NONE", "")); w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i * .05))) for i in range(6000)))' "$W/sounds/hiss.wav"
sword() { printf 'namespace ember\npub fn on_event(e: sdk.Event) needs { sdk.Game } {\n    if e.is("load") { sdk.run("defitem ember_blade kind=blade color=ff7030 power=%s\\ndefblock ember_ore texture=ember/ore glow=%s\\ndefsound ember_hiss file=ember/hiss") }\n%s\n}\n' "$1" "$2" "$3" > "$W/main.blood"; }
sword 9 3; echo 'Mod { name: "Ember" version: "1.0" about: "A warm blade" }' > "$W/mod.blood"
want "$(on bo push "$W")" "error: only" "a guest may not add a plugin"
want "$(on bo plugin list)" "error: only" "a guest may not even list them"
for w in "put ghost from=3" "put ghost from=99999999999999" "rollback ghost 99999999999999" "get ghost main.blood 99999999999999999999" "commit ghost" "cut ghost" "log ghost"; do want "$(on ada plugin $w)" "error: " "nonsense is answered: $w"; done
s=$(date +%s%N); want "$(on ada push "$W" --note "first try")" "ember is running, version 1" "an admin adds a plugin from another machine"; echo "     sent, built and proven in $((($(date +%s%N) - s) / 1000000)) ms"
has bo "its picture is on the guest's computer"; has bo "and so is its sound" sounds/hiss.wav
want "$(on srv sound ember_hiss)" "^ok" "which plays"
want "$(on srv as bo give ember_blade)" "^ok" "the guest gets the new weapon"
want "$(blade)" '"power":9' "it is as strong as it was made"
sword 30 9; s=$(date +%s%N); want "$(on ada push "$W")" "ember is running, version 2" "the admin changes it"; echo "     changed in $((($(date +%s%N) - s) / 1000000)) ms"
want "$(blade)" '"power":30' "the guest's weapon changed in their hand"
want "$(on srv as bo spend ember_blade)" "^ok" "and they never lost it"
png 32 90 "$W/textures/ore.png"; want "$(on ada push "$W")" "ember is running, version 3" "a change to a picture alone"; has bo "reaches the guest"
start cy "$B" --join 127.0.0.1:$P --name cy --hidden 230 --size 320,200 --script -
png 4096 0 "$W/textures/huge.png"; want "$(on ada push "$W")" "error: textures/huge.png: it is 4096 by 4096" "a picture that is too large is refused unread"; rm "$W/textures/huge.png"
echo "RIFF, or so it says, and on it goes for a while" > "$W/sounds/fake.wav"; want "$(on ada push "$W")" "error: sounds/fake.wav: it is neither Ogg Vorbis nor WAV" "nor is a sound that isn't one taken"; rm "$W/sounds/fake.wav"
want "$(on ada push "$W" --from 1)" "is at version 3, by ada#" "someone who started from an old version is told"
sword 31 9 '    let x: u32 = "no"'; r=$(on ada push "$W"); want "$r" "error: ember did not build; version 3 is still running" "a broken version is refused"; want "$r" "main.blood:4:" "and the compiler's line is sent back"
sword 31 9 '    if e.is("load") { let v: Vec<u32> = []; sdk.run("say ${v[e.args.len()]}") }'; r=$(on ada push "$W"); want "$r" "version 3 is still running" "a version that traps at once is refused"; want "$r" "trapped" "and the trap is sent back"
want "$(on srv plugins)" "ember.*running" "the good version runs on"
want "$(blade)" '"power":3[01]' "the weapon still works"
want "$(on ada plugin get ember main.blood)" '"rev":3' "its files can be read back"
rm -rf "$T/back"; want "$(on ada pull ember "$T/back"; grep -c power=30 "$T/back/ember/main.blood")" "^1" "and fetched whole"
want "$(on ada plugin rollback ember 1)" "running, version 4" "an earlier version comes back"
want "$(blade)" '"power":9' "with its old strength"
want "$(on ada plugin disable ember)" "ember is off" "it can be switched off"; until_ srv plugins "^ok" ; on srv plugins | grep -q "== ember" && sleep .5
want "$(on srv plugins | grep -c "== ember")" "^0" "and is gone"
want "$(on srv plugins | grep -c "== asleep")" "^0" "the one switched off on the Plugins page stays off"
want "$(on ada plugin enable ember)" "ember is running" "and on again"
want "$(on ada plugin log ember)" 'rollback to 1' "its history says who did what"
png 32 0 "$W/textures/ore.png"; has cy "someone who joined later has the pictures too"
want "$(on ada plugin remove ember)" "ember is gone" "it can be removed"
want "$(on ada plugin put nosuch from=2)" "error: there is no plugin named nosuch" "a change to a plugin that is not there is refused, and the server lives"
want "$(on ada plugin put ../evil)" "error: a plugin's name" "no name leads out of the folder"
on ada plugin put fine > /dev/null
want "$(on ada plugin file fine ../../x.blood QQ==)" "error" "nor does a file's"
want "$(on ada plugin file fine .hidden.blood QQ==)" "error" "nor a hidden one"
exit $bad
