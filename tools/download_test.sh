#!/usr/bin/env bash
# download_test.sh FILE.tar.gz   Plays a packaged game as somebody who just downloaded it: an empty home, no Blood, nothing
# but the menus. Makes a world, takes a picture, quits, starts again and carries on. No window opens. Pictures are kept in
# .build/download/shots.
set -u; cd "$(dirname "$0")/.."; tar=$(readlink -f "${1:?which .tar.gz?}"); d=$PWD/.build/download
[ ! -e "$d" ] || mv "$d" "$d.$(date +%s)"
mkdir -p "$d/home" "$d/shots" "$d/run"; chmod 700 "$d/run"; tar xzf "$tar" -C "$d" || exit 1
app=$(find "$d" -maxdepth 2 -name 'Bloodcraft*' -type f -perm -u+x | head -1); bad=0
[ -n "$app" ] || { echo "FAIL nothing to start in it"; ls -R "$d" | head -30; exit 1; }
say() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "FAIL $2"; bad=1; fi; }
start() { env -i HOME="$d/home" PATH=/usr/bin:/bin LANG=C.UTF-8 XDG_RUNTIME_DIR="$d/run" timeout 90 "$app" --menu --size 1280,720 --script "$1" >> "$d/log" 2>&1; }
command -v env >/dev/null; env -i PATH=/usr/bin:/bin sh -c 'command -v blood' >/dev/null && echo "note: blood is on this computer's own path, so this says nothing about living without it"
cat > "$d/first.play" <<'P'
until 20 see New world
expect hidden Continue
expect clear
on New world
click
until 10 see Make it and play
wait 0.4
on #name
click
wait 0.1
hold ctrl
tap a
free ctrl
type First home
wait 0.1
on Make it and play
click
until 30 pos = mode=survival
wait 2
expect clear
shot world
tap f2
wait 1.5
tap escape
wait 0.5
expect clear
shot pause
on Save and quit
click
wait 5
P
cat > "$d/again.play" <<'P'
until 20 see Continue
wait 1
expect see First home
expect clear
shot title
on Continue
click
until 30 pos = mode=survival
wait 1
shot again
P
start "$d/first.play"; say $? "a new world, a picture, saved and quit"
w=$(find "$d/home" -name '*.blood-world' | head -1); [ -n "$w" ]; say $? "the world is kept in ${w#"$d"/}"
[ -n "$(find "$d/home" -path '*/worlds/*.png')" ]; say $? "and a picture of where it was left"
[ -n "$(find "$d/home" -path '*/maps/*' -type f)" ]; say $? "and the map as far as it was explored"
p=$(find "$d/home" -path '*shots*' -name '*.png' | wc -l); [ "$p" -gt 0 ]; say $? "$p pictures are kept in the home folder"
start "$d/again.play"; say $? "started again, it offers to go on"
find "$d/home" -name '*.png' -path '*shots*' -exec cp {} "$d/shots" \;
grep FAIL "$d/log"; exit $bad
