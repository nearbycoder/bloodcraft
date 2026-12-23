# Texture packs

Put packs made for Minecraft Java, zips or folders, in `packs/` and press P. Several can be worn; the higher one wins. From a console: `packs` lists them, `pack A.zip, B.zip` wears both, `pack none` takes them off, `pack colors own` keeps our red grass. On the command line: `--pack "A.zip,B.zip"`, where a full path works too.

Bloodcraft ships no such pack and none of Mojang's art. Never add either, not even to a test: `skin_tests.blood` makes its own tiny packs.

## What is used

- Blocks and items, from `block`/`item` folders and the older `blocks`/`items`, following block states and models to the picture they name, and to the part of it they show.
- Color maps for grass and leaves, and the overlay on grass sides. Gray growth without a color map turns a green of our own.
- The map takes its colors from the pictures worn, also for land seen long ago ([map_dress.blood](../game/map_dress.blood)).
- Glass that is half clear stays so and tints what is behind it ([glass_shader.blood](../game/glass_shader.blood)). Alpha from 240 up counts as solid.
- Joined and varied textures from `optifine/ctm`, `mcpatcher/ctm` and `continuity/ctm`: `ctm`, `ctm_compact`, `horizontal`, `vertical`, `top`, `random`, `fixed` and `repeat`, with faces, weights and `symmetry=all`. [skin/joined.blood](../skin/joined.blood) reads the rules, [core/joined.blood](../core/joined.blood) picks a face's tile while meshing, and [game/joined.blood](../game/joined.blood) makes a tile when something in view first wears it. `pack at X Y Z SIDE` says what a side wears.
- Animation from `.mcmeta` files, with frame lists, times and blending.
- LabPBR `_n` and `_s` maps: bumps, shine, metal, glow. Also `_e` pictures that glow.
- Rails: `rail`, `rail_corner`, `powered_rail`, `detector_rail`, `activator_rail` and their `_on` pictures, laid flat along the line and up slopes. Gripping rails, and all rails without a pack, keep their own shape.
- The sun, the moon in its eight phases (in place of our great one), and the cracks in a block being dug.
- Belt, slots, item pictures, `pack.png` and the description. Overlay folders in `pack.mcmeta`.
- Anything from 8 to 512 pixels. Bigger pictures are averaged down. A stack may take 384 MB; past that everything shrinks.
- Sounds: steps, digging, placing, doors, levers, eating, blasts and a few more, from `sounds.json` or the usual file names. Ogg Vorbis, the first 4 seconds. The list is in [skin/sounds.blood](../skin/sounds.blood). `pack sounds own` keeps ours, and recordings you bring yourself come first.
- Liquids keep our look in the pack's color. `pack liquids pack`, or the switch on the P screen, shows the pack's own picture instead.

Ignored without harm: `ctm` rules that depend on a biome or height, `overlay` rules and the combined ones (`horizontal+vertical`), other mods' folders, custom sky, custom model shapes, creatures, music, fonts, text, clouds and the height in LabPBR maps.

A pack made for Bloodcraft can name things outright: `assets/bloodcraft/textures/block/veinmoss.png`, `veinmoss_top.png`, `item/hemite.png`.

## Why not creatures and model shapes

A creature's picture in a pack is a flat cut-out of one Minecraft animal: this patch is the pig's snout, that one its left hind leg. It fits only that animal's boxes. Our creatures are other animals, grown from a body plan and a few numbers (`Build` in [core/kinds.blood](../core/kinds.blood)), round where those are square, and their vertices carry a color and no place in a picture. Wrapping a pig's skin around a wader would put the snout on its knee. What could work is taking only colors, or fur and scales as a repeating pattern, from a pack; that needs texture coordinates on bodies first, and is a feature of its own.

A pack's block model is a list of boxes in sixteenths of a block, each side showing its own rectangle of a texture, sometimes tilted. The blocks they are for (stairs, lanterns, flower pots) are Minecraft's, and a changed shape would no longer match what our players bump into. Our own shapes are lists of boxes in sixteenths too ([core/models.blood](../core/models.blood)), so the plain part of such a model could become one: its untilted boxes. Two things would still be missing: a rectangle of the picture per side, and tilt. The outline for collisions should stay ours either way.

## Adding a block

`skin/names.blood` maps words in our names to pack files, and falls back on the kind of paint. A new block usually needs nothing. If a pack dresses it oddly, add a line to `BLOCK_WORDS`, `PLANT_WORDS` (for what stands up as crossed pictures) or `ITEM_WORDS`: first match wins, `!` after a file recolors it to our color. The third argument of `Registry.tex` (`pack`) overrides both. Signal blocks and crops always keep our pictures, since their marks and growth have to be read; only a pack that names them outright changes them.

## Safety

A pack is a stranger's file. `skin/source.blood` reads zips itself: no more than 65,535 entries, sizes checked before anything is unpacked, names with `..`, drives or links refused, picture sizes read before decoding, checksums checked. A bad file is skipped and the rest still works.
