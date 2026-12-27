#!/usr/bin/env bash
# Unpacks what tools/package made somewhere awkward and plays it as a stranger would: no Blood on the
# path, an empty home, a data folder with a space in it. Also puts the menu entry in and takes it out.
set -u; cd "$(dirname "$(readlink -f "$0")")/.."
T=$(mktemp -d "$PWD/.build/pk.XXXX"); bad=0; say() { [ "$1" = 0 ] && echo "ok   $2" || { echo "FAIL $2"; bad=1; }; }
mkdir -p "$T/an odd \$place" "$T/home"; tar -C "$T/an odd \$place" -xzf .build/dist/*.tar.gz; P=$(echo "$T/an odd \$place/"*)
new() { env -i HOME="$T/home" XDG_DATA_HOME="$T/my data" PATH=/usr/bin BLOODCRAFT_SOCKET="$T/s" "$@"; }
only() { exec env -i HOME="$T/home" XDG_DATA_HOME="$T/my data" PATH=/usr/bin BLOODCRAFT_SOCKET="$T/s" "$@"; }    # for use with &: its number is the launcher's own
D="$T/my data/bloodcraft"
has() { for _ in $(seq 600); do new "$P/bcraft" "$1" 2>/dev/null | grep -q -- "$2" && return 0; sleep .1; done; return 1; }
only "$P/Bloodcraft" --hidden 120 --solo --size 320,200 2> "$T/err" & g=$!
for p in plugins/*; do n=$(basename "$p" .blood); has plugins "== $n v[0-9]*: running"; say $? "$n runs with no compiler"; done
printf 'namespace mine\npub fn on_event(e: sdk.Event) needs { sdk.Game } { }\n' > "$D/plugins/mine.blood"
has plugins "mine v[0-9]*: not built: this computer has no Blood"; say $? "a plugin that needs a compiler says so"
has heard "needs the Blood compiler"; say $? "and the player is told in the game"
t=$SECONDS; kill -TERM $g; wait $g; say $? "it closes cleanly"; [ $((SECONDS - t)) -lt 30 ]; say $? "and as soon as it is asked"; [ -s "$T/err" ] && cat "$T/err"
ls "$D/worlds/"* >/dev/null 2>&1; say $? "the world is in the data folder"
[ -z "$(find "$P" -newer "$T/err" -type f)" ]; say $? "nothing was written beside the program"
if [ -e "$P/bin/tailcat" ]; then
  ls "$P/bin/tailcat-LICENSE"* > /dev/null 2>&1; say $? "the invite helper comes with its licence"
  only "$P/Bloodcraft" --hidden 60 --server --far --world far 2> "$T/far" & g=$!
  has "far code" "tc[A-Za-z0-9_-]\{60,\}"; say $? "and gives a code from the unpacked folder"
  kill -TERM $g; wait $g; say $? "a hosted world closes cleanly"
fi
# An update replaces a plugin the player never touched, and leaves an edited or deleted one alone.
set -- "$P"/plugins/*.blood; a=$(basename "$1"); b=$(basename "$2")
echo "// mine now" >> "$D/plugins/$b"; echo "// newer" >> "$P/plugins/$a"; echo "// newer" >> "$P/plugins/$b"
new "$P/Bloodcraft" --hidden 1 --solo --size 320,200 2>/dev/null
grep -q newer "$D/plugins/$a" && grep -q "mine now" "$D/plugins/$b" && ! grep -q newer "$D/plugins/$b"; say $? "updates keep edited plugins"
printf '#!/bin/sh\ntouch "%s/launched"\n' "$T" > "$P/Bloodcraft"   # a stand-in, so no window opens
XDG_DATA_HOME="$T/xdg" "$P/tools/desktop" >/dev/null && desktop-file-validate "$T/xdg/applications/bloodcraft.desktop"; say $? "a valid menu entry"
command -v gio >/dev/null && { gio launch "$T/xdg/applications/bloodcraft.desktop"; sleep .5; [ -e "$T/launched" ]; say $? "which starts the game"; }
XDG_DATA_HOME="$T/xdg" "$P/tools/desktop" --remove >/dev/null; [ -z "$(find "$T/xdg" -name '*bloodcraft*')" ]; say $? "and goes away again"
[ $bad = 0 ] && rm -rf "$T"; exit $bad
