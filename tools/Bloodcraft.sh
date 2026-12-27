#!/usr/bin/env bash
# Starts Bloodcraft from wherever this folder is. Worlds, settings and texture packs live in
# ${XDG_DATA_HOME:-~/.local/share}/bloodcraft, or ~/Library/Application Support/Bloodcraft on a Mac, so you
# can replace or move this folder freely.
set -u; mac=; [ "$(uname -s)" != Darwin ] || mac=1
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
[ -z "$mac" ] || export BLOODCRAFT_HOME=${BLOODCRAFT_HOME:-$HOME/Library/Application Support/Bloodcraft}
export BLOODCRAFT_HOME=${BLOODCRAFT_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/bloodcraft}

# Started by a double-click there is no terminal to read, so say it on the screen if we can.
tell() {
  echo "$1" >&2; [ -t 2 ] && return
  if [ -n "$mac" ]; then osascript -e 'on run a' -e 'display alert "Bloodcraft" message (item 1 of a)' -e 'end run' "$1" >/dev/null
  elif command -v kdialog >/dev/null; then kdialog --title Bloodcraft --error "$1"
  elif command -v zenity >/dev/null; then zenity --error --title Bloodcraft --text "$1"
  elif command -v notify-send >/dev/null; then notify-send Bloodcraft "$1"
  elif command -v xmessage >/dev/null; then xmessage "$1"; fi
}

mkdir -p "$BLOODCRAFT_HOME"/{worlds,packs,plugins,shaders,skins,.build,.shipped/{.shaders,.skins}} 2>/dev/null || { tell "Bloodcraft can't write to $BLOODCRAFT_HOME."; exit 1; }
# Things that belong to the program are linked, and follow the folder when it moves.
link() { if [ -L "$2" ] || [ ! -e "$2" ]; then ln -sfn "$1" "$2"; fi; }
from=$here
if [ -n "${APPIMAGE:-}" ] && [ "$here" = "${APPDIR:-}" ]; then
  # An AppImage is gone once this game ends, while another may still be running. So it leaves a copy, one for each version.
  from=$BLOODCRAFT_HOME/.program/$(stat -Lc %Y-%s "$APPIMAGE")
  if [ ! -e "$from" ]; then
    rm -rf "$from.$$"; mkdir -p "$from.$$"; cp -r "$here"/{sdk,docs,prebuilt,audio,assets} "$from.$$/"; chmod -R u+w "$from.$$"; mv -T "$from.$$" "$from" 2>/dev/null || rm -rf "$from.$$"
    find "$BLOODCRAFT_HOME/.program" -mindepth 1 -maxdepth 1 ! -path "$from" -mtime +30 -exec rm -rf {} + 2>/dev/null
  fi
  touch "$from"
fi
for d in sdk docs prebuilt audio assets; do link "$from/$d" "$BLOODCRAFT_HOME/$d"; done
link "$here/bin/bcraft" "$BLOODCRAFT_HOME/.build/bcraft"
# The plugins, shaders and skins that come with the game are yours to change. New versions replace only those
# you left alone, and ones you deleted stay deleted.
same() { diff -rq "$1" "$2" >/dev/null 2>&1; }
hand_over() { # FROM TO WHAT_WAS_SHIPPED
  local f n old mine; ! same "$1" "$3" || return 0
  for f in "$1"/*; do
    n=$(basename "$f"); old=$3/$n; mine=$2/$n
    if [ ! -e "$f" ] || same "$f" "$old"; then continue; fi
    if [ ! -e "$old" ]; then [ -e "$mine" ] || cp -r "$f" "$mine"; elif [ -e "$mine" ] && same "$old" "$mine"; then rm -r "$mine"; cp -r "$f" "$mine"; fi
    rm -rf "$old"; cp -r "$f" "$old"
  done
}
{
flock 9 2>/dev/null    # the game and bcraft may start at the same moment
hand_over "$here/plugins" "$BLOODCRAFT_HOME/plugins" "$BLOODCRAFT_HOME/.shipped"
for d in shaders skins; do hand_over "$here/$d" "$BLOODCRAFT_HOME/$d" "$BLOODCRAFT_HOME/.shipped/.$d"; done
} 9> "$BLOODCRAFT_HOME/.shipped/.lock"

# Your system's SDL3 if there is one, ours if not. A Mac's copy always has its own.
if [ -z "$mac" ]; then
if ldd "$here/bin/bloodcraft" 2>/dev/null | grep -q 'libSDL3.*not found'; then export LD_LIBRARY_PATH="$here/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"; fi
lack=$(ldd "$here/bin/bloodcraft" 2>&1 | grep -E 'not found|not a dynamic' | sed 's/^[[:space:]]*//' | sort -u)
if [ -n "$lack" ]; then tell "Bloodcraft can't start on this computer. It is missing:
$lack
See README.txt in $here."; exit 1; fi
fi

if [ "$(basename "$0")" = bcraft ]; then exec "$here/bin/bcraft" "$@"; fi
log=$BLOODCRAFT_HOME/last-run.txt
# A Mac watches the process it opened, so that one has to become the game. It has its own way to tell of a crash.
if [ -n "$mac" ] && [ ! -t 2 ]; then exec "$here/bin/bloodcraft" "$@" 2> "$log"; fi
# A server or a play (--script) has nobody to show a message to, and whoever stops it means the game and not this script.
case " $* " in *" --server "*|*" --script "*) exec "$here/bin/bloodcraft" "$@";; esac
if [ -t 2 ]; then exec "$here/bin/bloodcraft" "$@"; fi
"$here/bin/bloodcraft" "$@" 2> "$log" & g=$!
trap 'kill -TERM $g' TERM HUP INT    # logging out asks us; the game must hear it to save
wait $g; code=$?; while kill -0 $g 2>/dev/null; do wait $g; code=$?; done
[ $code = 0 ] || tell "Bloodcraft stopped unexpectedly.
$(tail -n 4 "$log")
The full message is in $log."
exit $code
