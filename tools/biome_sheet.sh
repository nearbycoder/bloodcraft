#!/usr/bin/env bash
# biome_sheet.sh OUT.png [SEED]   One picture of every biome, side by side. Build first; needs ImageMagick. FONT=file.ttf if labels are blank.
set -eu; cd "$(dirname "$0")/.."; out=${1:?OUT.png}; seed=${2:-2026}; d=$(mktemp -d .build/sheet.XXXX)
names=$(sed -n '/BIOME_NAMES: /,/^]/p' core/biomes.blood | grep -oP '"\K[^",]+(?=")'); n=0
export BLOODCRAFT_HOME=$PWD/$d
while read -r name; do
    n=$((n + 1)); f=$d/$(printf %02d $n).png
    tools/x shot "$f" --seed "$seed" --creative --run "time 0.2;biome $name;tp ~ ~34 ~" --look 0.7,-0.40 --size 640,360 > "$f.log" 2>&1 &
done <<< "$names"
wait
set --; i=0; while read -r name; do i=$((i + 1)); set -- "$@" -label "$name" "$d/$(printf %02d $i).png"; done <<< "$names"
magick montage "$@" -tile 6x5 -geometry 209x118+2+1 -background '#17131a' -fill '#efe6da' -pointsize 13 -font "${FONT:-/usr/share/fonts/noto/NotoSans-Bold.ttf}" miff:- | magick - -background "#17131a" -gravity center -extent 1280x720 "$out"
[ -n "${KEEP:-}" ] && echo "$d" || rm -r "$d"
