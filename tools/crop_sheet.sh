#!/usr/bin/env bash
# crop_sheet.sh OUT.png CROP...   Every stage of some crops and a wild one, labelled, one crop to a picture. Build first; needs ImageMagick.
# With NEAR=1 closer up, with FAR=1 from far off, to see what is left of the shape. FONT=file.ttf if labels are blank.
# One hidden game takes them all, so the graphics chip carries one and not fifteen.
set -eu; out=$(realpath -m "${1:?OUT.png}"); cd "$(dirname "$0")/.."; shift; name=crops$$; p=.build/$name.play; mkdir -p .build
back=4.6; w=640; h=300; [ -z "${NEAR:-}" ] || back=2.6; [ -z "${FAR:-}" ] || back=16
{ echo "# options: --creative"; echo "wait 1.5"; echo "run time 0.35"; echo "run fill -14 99 -9 14 99 20 loam"; echo "run fill -14 100 -9 14 106 20 air"; echo "run fill -4 99 0 5 99 0 wet_furrow"
  echo "run set 4 99 0 veinmoss"; echo "run tp 0.5 100.2 $back"; echo "wait 1"
  for c in "$@"; do
    echo "run fill -5 100 -1 6 106 1 air"; k=0
    for s in 0 1 2 3 wild; do echo "run crop $c $((k * 2 - 4)) 100 0 $s"; k=$((k + 1)); done
    echo "aim 0.5 101.2 0.5"; echo "wait 0.6"; echo "shot $c"
  done; } > "$p"
tools/play.py "$p" --size ${w},$h > "$p.log" 2>&1 || { tail -5 "$p.log" >&2; exit 1; }
n=("$@"); set --; for c in "${n[@]}"; do set -- "$@" -label "$c" ".build/play/$name/shots/$c.png"; done
magick montage "$@" -tile "${ACROSS:-3}x" -geometry ${w}x$h+3+2 -background '#17131a' -fill '#efe6da' -pointsize 20 -font "${FONT:-/usr/share/fonts/noto/NotoSans-Bold.ttf}" "$out"
rm -r "$p" "$p.log" ".build/play/$name"
