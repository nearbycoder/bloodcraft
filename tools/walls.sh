#!/usr/bin/env bash
# Proves that a plugin build can't look around or call out even if the compiler were turned against
# us: a stand-in for `blood` tries, from inside a real game.
cd "$(dirname "$0")/.."; R=$PWD; T=$(mktemp -d "$R/.build/walls.XXXX"); mkdir -p "$T/plugins" "$T/home/.blood/bin" "$T/tool"; bad=0
no() { echo "FAIL $1"; bad=1; }; ok() { echo "ok   $1"; }
grep -q landlock /sys/kernel/security/lsm 2>/dev/null || { echo "skip: this kernel has no Landlock, so only the compiler's own rules hold"; rm -r "$T"; exit 0; }
ln -s "$R/sdk" "$T/sdk"; echo secret > "$T/player.id"
python3 -c '
import socket,sys
s=socket.socket(); s.bind(("127.0.0.1",0)); s.listen(); s.settimeout(110); print(s.getsockname()[1],flush=True)
try: s.accept(); open(sys.argv[1],"w").write("called")
except OSError: pass' "$T/called" > "$T/port" & L=$!
for i in $(seq 1200); do [ -s "$T/port" ] && break; sleep .05; done
sleep 200 & V=$!
# The compiler itself may stand anywhere, also where a build may otherwise not look.
cat > "$T/tool/blood" <<X
#!/bin/bash
echo x > "$T/home/.cache/blood/kept"; cat "$T/player.id" > got; echo x > "$T/plugins/more.blood"; (exec 3<>/dev/tcp/127.0.0.1/$(cat "$T/port")); cat /proc/$V/environ > env; kill -TERM $V; echo done > ran
X
chmod +x "$T/tool/blood"; ln -s "$T/tool/blood" "$T/home/.blood/bin/blood"
printf 'namespace p\npub fn on_event(e: sdk.Event) needs { sdk.Game } { }\n' > "$T/plugins/p.blood"
HOME=$T/home BLOODCRAFT_HOME=$T BLOODCRAFT_SOCKET=$T/g.sock "${GAME:-$R/.build/bloodcraft}" --solo --fresh --hidden 110 --size 320,200 > "$T/log" 2>&1 & G=$!
D=$T/.build/plugins/p; for i in $(seq 1200); do [ -e "$D/ran" ] && break; sleep .05; done
[ -e "$D/ran" ] && ok "a build may write in its own folder" || { no "the build never ran"; cat "$T/log"; }
[ -s "$T/home/.cache/blood/kept" ] && ok "a build has the compiler's cache, also in a home that never saw Blood" || no "a build can't use the compiler's cache in a new home"
[ -s "$D/got" ] && no "a build read the player's secret" || ok "a build can't read the player's secret"
[ -e "$T/plugins/more.blood" ] && no "a build wrote a plugin" || ok "a build can't write outside its folder"
[ -s "$D/env" ] && no "a build read another program's environment" || ok "a build can't read another program's environment"
kill -0 $V 2>/dev/null && ok "a build can't stop another program" || no "a build stopped another program"
[ -e "$T/called" ] && no "a build reached the network" || ok "a build can't reach the network"
kill -INT $G 2>/dev/null; wait $G; kill $L $V 2>/dev/null; wait $L $V 2>/dev/null
# A build that is stopped as it starts really stops, or it would push the next one out.
S=$(mktemp -d "$R/.build/stop.XXXX"); mkdir -p "$S/.blood/bin"; printf '#!/bin/sh\nexec sleep 20\n' > "$S/.blood/bin/blood"; chmod +x "$S/.blood/bin/blood"
cc -w -o "$S/t" tools/stop_test.c game/native/confine.c game/native/limits.c -ldl -lm && "$S/t" "$S" && ok "a build stopped as it starts really stops" || no "a stopped build went on"
# A plugin that crashes, hangs or eats memory is caught, by the same files the game is made of.
cc -w -shared -fPIC -DPLUGIN -o "$S/bad.so" tools/release/crash_test.c && cc -w -o "$S/c" tools/release/crash_test.c -ldl -lpthread && "$S/c" "$S/bad.so" > "$S/log" 2>&1 && ok "whatever a plugin does, the game goes on" || { no "a bad plugin got through"; tail -5 "$S/log"; }
rm -r "$S"
[ $bad = 0 ] && rm -r "$T"; exit $bad
