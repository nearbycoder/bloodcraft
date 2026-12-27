# Adding an animal

Animals come in three groups, each with files of its own, so several people can add some at once:

| Group | Kinds, keeps, items | Habits | Bodies |
| --- | --- | --- | --- |
| Surface lands | `core/kinds_land.blood` | `core/ways_land.blood` | `game/animals_land.blood` |
| Air, water, small life | `core/kinds_wing.blood` | `core/ways_wing.blood` | `game/animals_wing.blood` |
| Cold, deep, far realms | `core/kinds_deep.blood` | `core/ways_deep.blood` | `game/animals_deep.blood` |

A plugin's animal is a `defmob` line and needs none of this; `like=tussock` gives it the body and habits of one of these.

## 1. The kind

Add a number for its body and a line at the **end** of your group's `*_kinds()`. Never put one in between or take one out: saves know kinds by name, but the wire and running plugins count places.

```blood
pub const TUSSOCK: u16 = 101    // land 101.., wing 201.., deep 301..

Kind { name: "tussock", body: TUSSOCK, build: .Strider, habit: .Graze, hp: 32.0, speed: 2.3, hours: .Day, herd: 5, prey: true,
    home: lives("scarlet_moor plum_heath chalk_leap:uncommon goldwood:rare"),
    wide: 0.44, high: 1.25, heft: 0.7, legs: Legs { n: 4, front: 0.40, back: -0.42, wide: 0.20, stride: 1.05, duty: 0.68 } },
```

- `home` lists the places it lives in, from `LANDS` in `core/casts.blood`: the thirty biomes, `caves`, `deeps`, `underworld`, `far_1`..`far_5`, or `surface` for every biome. A place alone means common; `:uncommon` comes up four tenths as often, `:rare` one tenth, and `:spare` only where a cast is thin. Aim for five to eight kinds a place. `cast` in the game says who lives where you stand, `cast goldwood` who lives there, and a test fails if a biome is left empty.
- For something that lives in liquid also say `haunt: .Ichor`. `build` still decides how it moves (`.Swimmer` swims, `.Kite` and `.Bell` float, the rest walk) and `habit` what it does when your own code has nothing to say.
- `hours` is `.Any`, `.Day`, `.Night` or `.Dusk` (dawn and dusk, dozing in between). `heft` makes it slow to start and turn. `wide` is half its width and `high` its height at size 1.
- The number of creatures around a player is the same however many kinds there are.

## 2. Keeping it

A line in `*_keeps()`: what it `likes`, what it `gives`, how often, `with` which tool, `ride`, `guard`. Taming, feeding, young that grow up, names, orders and saving follow from that. New items and blocks go in your group's `add_*` with the counts at the top of the file raised to match; the ranges of the groups after yours move by themselves. An item that only code hands out needs a line in `*_told()`, so the journal can say where it comes from.

`Mob.sign` (0 to 65535) is a fact your kind alone understands. Viewers see it and it is saved with a kept one: a color it has taken on, how full its bags are. `Pet.bag` holds what a kept one carries, is saved, and spills if it dies.

## 3. Its habit

`core/ways.blood` explains the four hooks: `*_mind` (each step of a wild one), `*_kept` (each step of a kept one with nothing more pressing to do), `*_use` (someone uses what they hold on it) and `*_hurt`. Set `m.aim`, `m.pace` and `m.hold(.Dig)` and return true, or return false to let the ordinary mind carry on. Keep them cheap: they run sixty times a second for every one of its kind, so look around only when a timer such as `m.busy` runs out.

Poses anyone can use: Calm, Feed, Sleep, Alert, Chase, Flee, Strike, Curl, Buried, Fly, Dying, Sit, Dig, Sniff, Call, Play, Show.

Two more places a kind may speak for itself, both in `core/wings.blood` and `core/ways_wing.blood`: `own_carry` moves what walking can't (wings, fins, leaps, swarms: `glide_to`, `paddle_along`, `leap_along`, `hang`), and `Game.own_spot` says whether this very block suits it when one would appear (a tree near for a tatter, seven blocks of ichor for a lull). The pose `Perch` is for what rides on a shoulder: `shoulder(p, yaw)` is where. A flock, shoal or swarm is one creature, with its number in `sign`; only the drawing makes many of it.

## 4. Its body

`draw_*` in your `game/animals_*.blood` gets a `Live`: everything about the moment, worked out once (see `game/animals.blood`). Draw into the `Pelt` with the shapes of `game/pelt.blood`:

- `g.loft(frame, [ribs...], dye, a.fine, frame.x)`: a smooth body through cross sections. Eight ribs make a torso.
- `g.leg(a, b, Shank { .. }, dye, nail, down)`: a leg with three bones on a foot that stays where it was put. `core/feet.blood` does the walking; give `legs` in the kind and nothing slides.
- `g.whip` for tails, horns and stalks, `g.flap` for ears and fins, `g.sheet` for wings, `g.egg`, `g.eye`.
- `Dye.hide` is what covers it: `COAT`, `FLEECE`, `PLUMES`, `SCALES`, `BARE`, `HORNY`, `WOVEN`, `WETS`, `LAMP`, with `fur` for the length of the hair and `marks` for stripes, spots and patches. Up close, hair is really there.
- `a.b` is the body's frame, already tilted by slopes, turns and starts; `a.lie(..)` lets it down to rest; `a.head(..)` holds the head up, puts it down to feed and lets it look around.
- `a.hue(0xRRGGBB)` for every color, so hurt, frozen and burning ones look it.

Use `a.fine` (0, 1, 2) to leave small things out from afar. From twenty blocks it should read by its outline alone.

## 5. Look at it

```
.build/bloodcraft --shot out.png --size 320,240 --creative --run "spawn tussock ~3 ~ ~-3" --strip tussock,16,0.1,3.2 [--then "pose 20 feed"]
```

films it as a strip of moments (several in one run: `--strip tussock+hark,8,0.1,3.2,walk`), from the side and from three quarters. Watch the feet against the ground, the turns, the stops, feeding, resting (`pose 20 sleep`), and a blow (`mob ID hurt 3`). `bloodcraft --pieces` prints what a step and a drawing cost.

## The animals of the cold, the deep and the far realms

| Animal | Where, when | Known for | What it is to you |
| --- | --- | --- | --- |
| muffle | rime, tundra, blue shelf; day | the herd rings round its young, shoulder to shoulder, against hunters and cold nights | kept (frostbean, drumroot, snugpod): combed for down, the warmest clothes; sit beside one and you don't freeze |
| sneap | the same | lies in the snow with only its ears out, creeps, leaps nose first | takes small prey, never the last one; arches and hisses if you crowd its meal |
| hark | the same and high, wild places, rare; dusk | everything else makes way for it | opens a burning fan and roars; back off, or stand by a lamp, and it lets you; its quills make darts |
| glean | rime, ash, cones; dusk | sits in a ring round any fight and eats what is left | seeing one tells you of trouble, or that you look like it; kept (raw haunch, gourdflesh), it fetches what you drop |
| dowse | caves | eyeless; feels steps, taps the rock and listens | creep and it never knows; kept (gloamcap, candleroot, peepcap), it points at hunters through walls and says which way |
| pendle | cave roofs | hand over hand along the roof, a lamp in its chest | light, and a warning: it goes dark when something is near |
| grist | deep caves | licks ore, and its crystals take that color | its color says what is in the rock; kept (coal), feed it an ore and it finds more; five eaten, two gristglass |
| galloon | underworld shores | a raft of crust with fire in the seams | kept (cinderpod, oilseed, slagnut), it carries you over any liquid, dry and fast |
| trine | far realms 1, 3, 5 | three legs, three eyes, a ring of stones | stand quietly by it and it mends you |
| wend | far realms 2, 4 | a face and nine hoops; plays round you, then leads | it always goes ahead toward your bed; kept (lampbean, glassgrape, belldew), it never stops |

## Food, and those who come for it uninvited

- A kind can like several things: its `likes` in the `Keep`, and any crop that names it, `r.fodder("sallow", PAGECOLE)` or `feeds=sallow` in `defcrop`. Ask `g.eats(kind, item)`, never `likes` alone, and look there first in a `*_use` of your own, or your animal will do its trick when it is offered dinner. `g.tastes(kind)` is the list in words, as the screen shows it.
- A wild one that nobody has hurt doesn't fear a person who holds out what it likes. Those of the land and the first sixteen walk up to it (`tempted` in herd.blood).
- Scrumps raid at dusk, by rules a player can learn: they sit up by the field and chitter for five seconds before going in, take at most three plants each, all of one kind, and only food; plants are picked, not dug out; fewer than four ripe plants together are left alone. They never touch what grows on a tree, from a roof, in liquid or only in the dark, nor a gnashgourd, which has teeth. A fence keeps them out. So do someone standing close, a land claim, and any kept guard within 13 blocks, asleep or not.
- `tests/play/feeding.py [ANIMAL...]` feeds every crop to its animals in a running game, by mouse.
