#!/usr/bin/env bash
# Makes shaders/pictures/NAME.png, the pictures Settings shows of each shader file: one view, drawn with each. Run it after
# adding or changing a shader:  tools/shader_pictures.sh [NAME...]     needs a build, and magick or convert for the size.
set -eu; cd "$(dirname "$0")/.."; mkdir -p shaders/pictures .build/shaders; im=$(command -v magick || command -v convert)
[ $# -gt 0 ] || set -- none $(cd shaders && ls *.glsl | sed 's/\.glsl//')
for n in "$@"; do
  timeout 100 .build/bloodcraft --shot ".build/shaders/$n.png" --page view --size 960,540 --seed 3 --look 2.2,-0.09 --frames 40 --gfx high $([ "$n" = none ] || echo --shader "$n") > ".build/shaders/$n.log" 2>&1 || { tail -3 ".build/shaders/$n.log"; exit 1; }
  "$im" ".build/shaders/$n.png" -resize 480x270 -dither FloydSteinberg -colors 256 -strip "shaders/pictures/$n.png"; echo "shaders/pictures/$n.png"
done
