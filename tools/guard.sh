#!/usr/bin/env bash
# Proves on a real game that plugins can't reach past the SDK, that the control socket can't be
# tricked or used to start an agent. Never starts a real AI: `claude` here is a stand-in.
cd "$(dirname "$0")/.."; R=$PWD; T=$(mktemp -d "$R/.build/guard.XXXX"); mkdir "$T/plugins" "$T/bin"; C=$R/.build/bcraft; bad=0; G=
export BLOODCRAFT_HOME=$T BLOODCRAFT_SOCKET=$T/g.sock; ln -s "$R/sdk" "$T/sdk"; ln -s "$R/docs" "$T/docs"; mkdir -p "$T/.build"; ln -s "$C" "$T/.build/bcraft"
printf '#!/bin/sh\nprintf "<%%s>\\n" "$@" > "%s/args"; echo hello\n' "$T" > "$T/bin/claude"; chmod +x "$T/bin/claude"
trap '[ -z "$G" ] || kill -INT $G 2>/dev/null' EXIT; no() { echo "FAIL $1"; bad=1; }; ok() { echo "ok   $1"; }
run() { PATH="$T/bin:$PATH" "$R/.build/bloodcraft" --solo --fresh --hidden 230 --size 320,200 >> "$T/log" 2>&1 & G=$!; }
up() { for i in $(seq 1200); do "$C" pos > /dev/null 2>&1 && return 0; sleep .05; done; return 1; }
# A path that names a file is left alone.
echo precious > "$T/g.sock"; run; sleep 1; [ "$(cat "$T/g.sock")" = precious ] && ok "a file where the socket should be survives" || no "the game replaced a file"
kill -INT $G; wait $G; rm "$T/g.sock"
bad_plugin() { printf 'namespace %s\n%s\n' "$1" "$2" > "$T/plugins/$1.blood"; }
EV='pub fn on_event(e: sdk.Event) needs { sdk.Game }'
bad_plugin x_host "$EV { provide { std.sys.Host } { let _ = try std.sys.Fs.read(\"/etc/passwd\") } }"
bad_plugin x_libc "$EV { provide { std.os.Libc } { let _ = try std.os.lstat_bytes(\"/etc/passwd\") } }"
bad_plugin x_raw "$EV { provide { std.Unsafe } { let p: std.ffi.Ptr<u8> = std.ffi.Ptr.from_raw(4096); sdk.run(\"say \${p.read()}\") } }"
bad_plugin x_extern "extern service C { fn sys(c: std.ffi.CStr) -> i32 = \"system\" }
$EV { provide { C } { let _ = C.sys(c\"true\") } }"
bad_plugin x_export "@export(\"plugin_more\") pub fn more() -> i32 { provide { std.os.Libc } { if (try std.os.lstat_bytes(\"/etc/passwd\")) is .Ok(_) { 1 } else { 0 } } }
$EV { }"
bad_plugin x_needs "pub fn on_event(e: sdk.Event) needs { sdk.Game, std.sys.Fs } { let _ = try std.sys.Fs.read(\"/etc/passwd\") }"
bad_plugin x_net "$EV { provide { std.sys.Net } { } }"
bad_plugin good "$EV { if e.is(\"load\") { sdk.Game.bind(4096); sdk.run(\"defblock good_one\"); sdk.run(\"@ivo spend\"); sdk.run(\"as ivo @ivo spend\") } }"
bad_plugin slow "$EV { if e.is(\"load\") { let n: u64 = 0; while n < 9000000000000 { let v: Vec<Vec<u8>> = []; for i in 0..200u64 { v.push(Vec.zeroed_u8(100 + i)) }; n += v.len() } } }"
echo 'Package { name: "package", caps: [.Fs, .Net, .Process], deps: [Dep { name: "sdk", allow_ffi: true }], ffi: Ffi { symbols: ["*"] } }' > "$T/plugins/package.blood"
# A link lying where a build file goes: the link is replaced, never what it leads to.
echo mine > "$T/victim"; mkdir -p "$T/.build/plugins/good"; ln -s "$T/victim" "$T/.build/plugins/good/workspace.blood"
run; up || no "the game did not start"
[ "$(stat -c %a "$T/g.sock" 2>/dev/null)" = 600 ] && ok "only this user can open the socket" || no "socket mode"
# The compilers get as long as the game lives: a busy machine is no hole.
while kill -0 $G 2>/dev/null; do s=$("$C" plugins); grep -q "building\|waiting to build" <<< "$s" || break; sleep .1; done
for p in x_host x_libc x_raw x_extern x_needs x_net; do grep -q "== $p v[0-9]*: build error" <<< "$s" && ok "refused: $p" || { no "$p was not refused"; grep "== $p" <<< "$s"; }; done
# An entry point nobody asked for is left out of the library, or refused.
nm -D --defined-only "$T"/.build/plugins/x_export/*.so 2>/dev/null | grep -q plugin_more && no "a plugin exported its own entry point" || ok "a plugin adds no entry points"
grep -q "== package" <<< "$s" && no "a plugin called package" || ok "a plugin can't be called package"
[ "$(cat "$T/victim")" = mine ] && [ -f "$T/.build/plugins/good/workspace.blood" ] && [ ! -L "$T/.build/plugins/good/workspace.blood" ] && ok "writing build files follows no link" || no "a build file was written through a link"
"$C" blocks | grep -q good_one && ok "binding again does no harm" || no "the good plugin did not run"
for i in $(seq 1200); do "$C" plugins | grep -q "== slow .*stopped" && break; sleep .05; done
"$C" plugins | grep -q "== slow .*stopped" && "$C" "defblock after_slow" | grep -q ok && ok "a plugin stopped in the middle of its work doesn't freeze the game" || { no "the slow plugin"; "$C" plugins | grep "== slow"; }
[ -e "$T/args" ] && no "a plugin reached the companion" || ok "a plugin can't direct a companion"
# An agent holds this socket itself, so it must not be a way to start another one, or to choose who thinks.
for l in "@ivo --tools=default"$'\x01'"--dangerously-skip-permissions" "make a house" "agent add evil command rm"; do "$C" "$l" 2>&1 | grep -q '^error' || no "the socket took: $l"; done; sleep 1
[ -e "$T/args" ] && { no "the control socket started an agent"; cat "$T/args"; } || ok "the control socket starts no agent"
"$C" "companion ivo begin something secret" > /dev/null; "$C" "companion ivo mood thinking" > /dev/null
L=$T/worlds/home.admin.log; for i in $(seq 1200); do grep -q "companion ivo begin" "$L" 2>/dev/null && break; sleep .05; done
[ "$(stat -c %a "$L" 2>/dev/null)" = 600 ] && grep -q '^20.*Z  console: companion ivo begin \.\.\.$' "$L" && ! grep -q "dangerously\|secret\|mood" "$L" && ok "using a companion is written down, but not what was said" || { no "the record of powers"; ls -l "$L"; cat "$L"; }
"$C" "host key" | grep -qE '^[0-9a-f]{64}$|^ok [0-9a-f]{64}$' && [ "$(stat -c %a "$T/server.key")" = 600 ] && ok "the host can read out the server's key, and only they can read the file" || { no "host key"; "$C" "host key"; }
kill -INT $G; wait $G || no "the game exited badly"
[ $bad = 0 ] && rm -r "$T"; exit $bad
