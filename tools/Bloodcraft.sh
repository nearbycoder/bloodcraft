#!/usr/bin/env bash
# Starts Bloodcraft from wherever this folder is. Worlds, settings and texture packs live in
# ${XDG_DATA_HOME:-~/.local/share}/bloodcraft, so you can replace or move this folder freely.
set -u
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
export BLOODCRAFT_HOME=${BLOODCRAFT_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/bloodcraft}

# Started by a double-click there is no terminal to read, so say it on the screen if we can.
tell() {
  echo "$1" >&2; [ -t 2 ] && return
  if command -v kdialog >/dev/null; then kdialog --title Bloodcraft --error "$1"
  elif command -v zenity >/dev/null; then zenity --error --title Bloodcraft --text "$1"
  elif command -v notify-send >/dev/null; then notify-send Bloodcraft "$1"
  elif command -v xmessage >/dev/null; then xmessage "$1"; fi
}

mkdir -p "$BLOODCRAFT_HOME"/{worlds,packs,plugins,.build,.shipped} 2>/dev/null || { tell "Bloodcraft can't write to $BLOODCRAFT_HOME."; exit 1; }
# Things that belong to the program are linked, and follow the folder when it moves.
link() { if [ -L "$2" ] || [ ! -e "$2" ]; then ln -sfn "$1" "$2"; fi; }
for d in sdk docs prebuilt audio; do link "$here/$d" "$BLOODCRAFT_HOME/$d"; done
link "$here/bin/bcraft" "$BLOODCRAFT_HOME/.build/bcraft"
# The plugins that come with the game are yours to change. New versions replace only those you left
# alone, and ones you deleted stay deleted.
same() { diff -rq "$1" "$2" >/dev/null 2>&1; }
{
flock 9 2>/dev/null    # the game and bcraft may start at the same moment
for f in "$here"/plugins/*; do
  n=$(basename "$f"); old=$BLOODCRAFT_HOME/.shipped/$n; mine=$BLOODCRAFT_HOME/plugins/$n
  if same "$f" "$old"; then continue; fi
  if [ ! -e "$old" ]; then [ -e "$mine" ] || cp -r "$f" "$mine"; elif [ -e "$mine" ] && same "$old" "$mine"; then rm -r "$mine"; cp -r "$f" "$mine"; fi
  rm -rf "$old"; cp -r "$f" "$old"
done
} 9> "$BLOODCRAFT_HOME/.shipped/.lock"

# Your system's SDL3 if there is one, ours if not.
if ldd "$here/bin/bloodcraft" 2>/dev/null | grep -q 'libSDL3.*not found'; then export LD_LIBRARY_PATH="$here/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"; fi
lack=$(ldd "$here/bin/bloodcraft" 2>&1 | grep -E 'not found|not a dynamic' | sed 's/^[[:space:]]*//' | sort -u)
if [ -n "$lack" ]; then tell "Bloodcraft can't start on this computer. It is missing:
$lack
See README.txt in $here."; exit 1; fi

if [ "$(basename "$0")" = bcraft ]; then exec "$here/bin/bcraft" "$@"; fi
log=$BLOODCRAFT_HOME/last-run.txt
# A server has nobody to show a message to, and whoever stops it means the game and not this script.
case " $* " in *" --server "*) exec "$here/bin/bloodcraft" "$@";; esac
if [ -t 2 ]; then exec "$here/bin/bloodcraft" "$@"; fi
"$here/bin/bloodcraft" "$@" 2> "$log" & g=$!
trap 'kill -TERM $g' TERM HUP INT    # logging out asks us; the game must hear it to save
wait $g; code=$?; while kill -0 $g 2>/dev/null; do wait $g; code=$?; done
[ $code = 0 ] || tell "Bloodcraft stopped unexpectedly.
$(tail -n 4 "$log")
The full message is in $log."
exit $code
