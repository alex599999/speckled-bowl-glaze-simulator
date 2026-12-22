#!/bin/zsh
# Makes every surface picture again (about a minute): the glaze flow, the maps, the daylight room and the light table.
cd "$(dirname "$0")"; mkdir -p out; F=(-framework CoreGraphics -framework ImageIO -framework CoreFoundation)
for p in glaze_flow surface_maps daylight_room light_table; do clang -O3 -ffast-math -Wno-everything -o out/$p $p.c $F || exit 1; done
[[ -f out/glaze_lut_48x48_rgba32f.bin ]] || (cd out && ./light_table)
[[ -f out/film_5.bin && $1 != all ]] || out/glaze_flow profile.txt out
for m in clay,light skin fields streak fleck bloom crack speck form table; do out/surface_maps profile.txt out out/glaze_lut_48x48_rgba32f.bin out $m & done; wait
[[ -f out/room_light.hdr && $1 != all ]] || out/daylight_room out 64
