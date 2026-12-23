# Ores and metals

What lies in the ground, where to look for it, and what each is for. The deposits are the table `LODES` in [ores.blood](../core/ores.blood); blocks, items and recipes are in [ore_blocks.blood](../core/ore_blocks.blood).

## Where to look

Caves pay better than blind shafts: ore is laid bare on their walls, floors and roofs on top of what the rock holds. Metals are uneven over the land, so one valley may be full of silver and the next have none.

| ore | needs a pick of | lies as | look |
|---|---|---|---|
| coal (coalclot) | rib | handfuls, and seams in hills | dark lumps |
| copper | rib | long winding veins, cliffs too; more on ash | threes of round beads |
| tin | rib | thin tilted beds; more in the rime | crossed needles |
| iron | bone or copper | broad beds, and veins high in mountains | bands from side to side |
| lead | bone or copper | solid lumps | cubes |
| silver | iron | chimneys going up; twice as much in the rime | branches |
| gold | iron | winding threads, deep; more in goldwood | a wavy thread |
| hemite | bone or copper | handfuls below 45 | diamonds |
| sunshard | iron | rare handfuls below 20 | stars |
| quartz | rib | chimneys, and hollow geodes to break into | upright prisms |
| sulfur | rib | beds just over the deep ichor; far more under ash | rings |
| amber | hands | soil under woods | drops |
| amethyst | rib | geodes below 28, away from lakes | violet crystal |
| paydirt | hands | beds of seas and lakes; gives gold nuggets | grains in gravel |
| driftstone | rib | cave roofs, since it is lighter than air | pale blue |
| obsidian | iron | floors and shores of deep ichor, and wherever a source of ichor touches lymph | black glass |

![Every ore, labelled](shots/ores-wall.png)

![Copper and tin in a cave wall](shots/ores-cave.png)

![A copper canyon](shots/ores-cliff.png)

Ore in the ground shows the rock it lies in behind its flecks: the cell remembers which (`HOSTS` in [ores.blood](../core/ores.blood)), and so does ore from plugins. Ore you put down has rock of its own. Texture packs keep their own pictures.

## How much there is

Counted over 400 chunks spread across the land (seed 7). "Laid bare" is the share that touches open air, a cave or liquid. The last columns say how much of it lies in each band of height.

| ore | a chunk | in chunks | y | laid bare | 0-15 | 16-31 | 32-47 | 48-63 | 64-79 | 80-95 | 96+ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| coalclot | 56.8 | 99% | 17 to 95 | 9% | 0% | 31% | 41% | 22% | 4% | 0% | 0% |
| copper ore | 61.9 | 94% | 14 to 83 | 9% | 0% | 11% | 44% | 28% | 14% | 0% | 0% |
| tin ore | 19.2 | 73% | 23 to 77 | 9% | 0% | 24% | 48% | 21% | 5% | 0% | 0% |
| iron ore | 45.5 | 92% | 8 to 105 | 10% | 10% | 39% | 36% | 11% | 1% | 0% | 0% |
| lead ore | 11.6 | 56% | 8 to 44 | 8% | 21% | 47% | 31% | 0% | 0% | 0% | 0% |
| silver ore | 13.5 | 62% | 6 to 47 | 9% | 14% | 52% | 32% | 0% | 0% | 0% | 0% |
| gold ore | 12.9 | 75% | 1 to 36 | 7% | 49% | 48% | 2% | 0% | 0% | 0% | 0% |
| hemite ore | 35.2 | 100% | 2 to 45 | 6% | 37% | 35% | 26% | 0% | 0% | 0% | 0% |
| sunshard ore | 6.2 | 96% | 1 to 19 | 4% | 80% | 19% | 0% | 0% | 0% | 0% | 0% |
| quartz ore | 18.3 | 83% | 14 to 79 | 11% | 0% | 41% | 38% | 15% | 3% | 0% | 0% |
| sulfur ore | 16.5 | 54% | 6 to 26 | 7% | 46% | 53% | 0% | 0% | 0% | 0% | 0% |
| amber loam | 1.1 | 22% | 39 to 82 | 4% | 0% | 0% | 31% | 57% | 10% | 0% | 0% |
| paydirt | 2.4 | 19% | 4 to 41 | 100% | 43% | 38% | 18% | 0% | 0% | 0% | 0% |
| driftstone | 6.6 | 63% | 10 to 75 | 72% | 2% | 41% | 37% | 16% | 1% | 0% | 0% |
| obsidian | 13.9 | 45% | 1 to 16 | 31% | 99% | 0% | 0% | 0% | 0% | 0% | 0% |
| quartz crystal | 5.9 | 11% | 23 to 46 | 78% | 0% | 49% | 50% | 0% | 0% | 0% | 0% |
| amethyst crystal | 3.7 | 4% | 11 to 28 | 77% | 16% | 83% | 0% | 0% | 0% | 0% | 0% |

Where to go for more of one, by [BOUNTIES](../core/ores.blood): the biome that has most, and how much a chunk of it holds against the middle biome (24 chunks of each, seed 7). Obsidian is counted below 20 only: the hills of a nightglass field are made of it.

| ore | best biome | a chunk there | a chunk in most |
|---|---|---|---|
| coal | storm highlands, then jade steps | 114.6 | 49.9 |
| copper | verdigris canyons, then jade steps | 286.3 | 38.6 |
| tin | storm highlands, then the rime | 59 | 14.4 |
| iron | rustwood, then storm highlands | 91.6 | 47.1 |
| lead | hollow karst, then the rime | 34.1 | 10.3 |
| silver | storm highlands, then needle choir | 61.1 | 10.2 |
| gold | jade steps, then palecap wood | 23.8 | 15.6 |
| hemite | plum heath, then singing reef | 73.4 | 33 |
| sunshard | palecap wood, then nightglass field | 7 | 6.1 |
| quartz | storm highlands, then violet glasswaste | 42 | 15.3 |
| sulfur | cinder cones, then saffron dunes | 65.7 | 11.6 |
| amber | palecap wood, then jade steps | 9.1 | 0 |
| obsidian | cinder cones, then nightglass field | 39.5 | 11.1 |

To count again after changing `LODES`, print `ore_table` from [ores_tests.blood](../core/ores_tests.blood).

## What each is for

Raw metal smelts one for one at a forge, which wants fuel. Bronze is 3 copper and 1 tin (makes 4); steel is 2 iron and 2 coal (makes 1). Nine nuggets make an ingot, nine ingots a block. Machines (the foundry plugin) get two or three ingots out of a raw lump.

| | pick: speed, uses | blade: harm, pace, uses | armor | alone does |
|---|---|---|---|---|
| copper | 4.4, 210, opens iron | 24, .40, 190 | light and warm | wires, coils; turns green in the open |
| bronze | 4.8, 720, opens iron | 28, .42, 680 | lasts | cheap and lasting, for whoever has not dug steel yet |
| iron | 6.2, 480, opens gold | 33, .42, 460 | solid, cold | gears, plates, bars, striker, spear |
| steel | 7.6, 1500, opens all | 43, .44, 1400 | the best | bow, frames, borer bits |
| gold | 14, 90, opens iron | 22, .24, 90 | thin, very warm, heals | fastest there is, soonest gone |
| obsidian | 11, 240, opens all | 46, .50, 170, bleeds | | sharpest, brittle |
| silver | | 27, .36, 380 | | 1.7 times the harm to creatures of the night |

Lead makes heavy darts. Tin makes pails. Sulfur makes burst darts, strikers and ember darts, and burns long. Quartz makes clear glass and tiles. Amber seals copper at the stage it has reached (make sealed blocks, or right-click a block with it), and makes lamps. Amethyst makes the lode fork: right-click, and it tells which way the nearest ore lies within 18 blocks. Driftstone makes liftbladders for ships, and drift boots, in which no fall hurts.

Metal, quartz and obsidian are also cut to shape, three or so blocks at a time and without a forge: `copper_`, `green_copper_` and `iron_` slabs and stairs, copper and lead roofs, iron and steel doors, an iron fence, trapdoor and ladder, quartz pillars, walls and arches, obsidian walls and arches, gold pillars, and a copper lantern. `iron_bars` are thin and reach for what stands beside them. A roof of bare copper goes green in about the time a wall does and stays as it was turned; one of copper tiles keeps its color. (core/ore_cuts.blood)

![A hall of metal, quartz and obsidian](shots/ores-built.png)

## Ores in a plugin

    defblock moonsilver paint=ore base=cfc3b4 accent=a0e0ff hard=3 fleck=star
    defvein moonsilver count=2 low=8 high=40 size=14 shape=winding biome=rime,moor patchy=0.6

- `shape`: `clump` (a loose handful, the default), `winding` (`size` is its length), `sheet` (a tilted bed `size` wide each way, at most 8), `pipe` (`size` high), `lump` (about `size` blocks in a ball), `soil` (under the turf), `bed` (the floor of a sea or lake).
- `biome`: kinds of country (`moor`, `goldwood`, `ash`, `rime`; every biome counts as one of them) or single biomes (`verdigris_canyons`, or just `verdigris`), with commas. Left out, it is everywhere.
- `count`: how many start in a chunk; 0.2 is one in five chunks.
- `patchy`: 0 is even, 1 leaves some country full and some empty.
- `deep`: another block to use where the rock is dark.
- `fleck` on the block: `lump diamond star bubble needle band branch cube thread prism ring drop grain`.
