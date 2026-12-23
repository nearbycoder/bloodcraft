#!/usr/bin/env bash
# orchard_sheet.sh OUT.png [CROP...]   Every stage of the crops in core/crops_b.blood, each where it stands: under leaves, in a pool, from a roof.
# Build first; needs ImageMagick. A game takes five of them. BACK=4.4 blocks away, ACROSS=3 columns, SIZE=640,300, FONT=file.ttf if labels are blank.
set -eu; cd "$(dirname "$0")/.."; out=${1:?OUT.png}; shift
[ $# -gt 0 ] || set -- knucklefig heartpear slagnut inkcurrant fleeceboll dewpaddle tallowrush peepcap stonebeard gutbloom glasscabbage snugpod voltquill hourbell gnashgourd
name=orchard_sheet_$$; back=${BACK:-4.4}; size=${SIZE:-640,300}; mkdir -p .build
# Five to a game, so that each is done well inside the deadline of a play.
scene() { # scene FILE CROP...
local k f=$1; shift
echo "# options: --creative --radius 3 --size $size" > "$f"
{ echo "wait 1"; echo "run time 0.2"
for c in "$@"; do
    y=100; eye=100; look=100.3; stages="0 1 2 3"; floor=loam; bed="run fill -5 99 0 5 99 0 wet_furrow"
    case $c in
        knucklefig|heartpear|slagnut) y=101; look=101.7; bed="run fill -5 102 0 5 102 0 ${c}_leaves" ;;
        dewpaddle) eye=100.5; bed="run fill -5 99 -2 5 99 3 lymph" ;;
        tallowrush) eye=100.5; bed="run fill -5 99 -2 5 99 3 ichor" ;;
        stonebeard) y=101; look=101.5; bed="run fill -6 102 -3 6 102 1 bonestone" ;;
        gutbloom) bed="run fill -5 99 0 5 99 0 marrow" ;;
        glasscabbage|snugpod) floor=frostloam ;;
    esac
    k=-3; case $c in hourbell|gnashgourd) stages="0 1 2 3 4"; k=-4 ;; esac
    echo "run fill -14 100 -9 14 107 20 air"; echo "run fill -14 98 -9 14 99 20 $floor"; echo "$bed"
    for s in $stages; do echo "run crop $c $k $y 0 $s"; k=$((k + 2)); done
    printf 'run tp 0.5 %s %s\naim 0.5 %s 0.5\nwait 1.2\nshot %s\n' "$eye" "$back" "$look" "$c"
done; } >> "$f"
}
n=("$@"); at=(); k=0
while [ $k -lt ${#n[@]} ]; do scene ".build/${name}_$k.play" "${n[@]:$k:5}"; tools/x play ".build/${name}_$k.play" > ".build/${name}_$k.log" 2>&1 & at+=($!); k=$((k + 5)); done
for j in "${at[@]}"; do wait "$j" || { cat .build/${name}_*.log >&2; exit 1; }; done
set --; for c in "${n[@]}"; do set -- "$@" -label "$c" .build/play/${name}_*/shots/$c.png; done
magick montage "$@" -tile "${ACROSS:-3}x" -geometry +3+2 -background '#17131a' -fill '#efe6da' -pointsize 20 -font "${FONT:-/usr/share/fonts/noto/NotoSans-Bold.ttf}" "$out"
rm -r .build/${name}_*.play .build/${name}_*.log .build/play/${name}_*
