# Writing a plugin

Save a file in `plugins/` and it is live within a second, in the game you are playing. Save again and the new version takes over, keeping what it remembered. A compile error leaves the old one running; `/plugins` shows the message. The Plugins page (main menu, or Escape in a world of your own) shows what each adds and what is wrong with it, and turns one off for every world on this computer; those are listed in `plugins/.hidden`. Its description is `about` in `mod.blood`, or the `///` lines at the top of the file.

    namespace springs                       // the same as the file name

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") { sdk.run("defblock spring paint=glow base=1f8f7a accent=a8fff0 glow=9") }
        if e.is("break") && e.arg(0) == "spring" { sdk.run("explode ${e.arg(1)} ${e.arg(2)} ${e.arg(3)} 2") }
    }

`bcraft new NAME` writes a starting point. A plugin runs on the server, so everyone connected sees what it does and nobody has to install it.

## One file or a folder

`plugins/NAME.blood` is enough for most. A folder `plugins/NAME/` may hold:

| What | For |
| --- | --- |
| `*.blood` | The code, in as many files as you like. Each starts with `namespace NAME`. |
| `mod.blood` | Who you are and what you need. |
| `api/*.blood` | Code you lend to others, in `namespace NAME_api`. |
| `textures/*.png` | Pictures for blocks, items and screens. |
| `sounds/*.ogg` `sounds/*.wav` | Recorded sounds, up to 1 MB each. |
| `music/*.ogg` | Songs, up to 3 MB each and 24 MB in all. |

    Mod {
        name: "Tall trees"
        version: "1.2.0"
        about: "Trees that take an axe and an afternoon"
        needs: ["foundry 1.1"]     // must be running first; the number is the least version
        after: ["springs"]         // only the order, if it is there at all
    }

A plugin that lacks something waits. In this guide an example that starts with `namespace` is a whole plugin, and `tools/x guide` compiles and runs each of them.

## Events

`on_event` gets everything that happens. `e.is("name")` tests it; `e.arg(n)`, `e.int(n)` and `e.num(n)` read its arguments; `e.rest(n)` is all the text from the nth on.

`load` · `unload` · `tick SECONDS` (20 a second) · `break|place BLOCK X Y Z PLAYER` · `touch BLOCK X Y Z PLAYER ITEM` (any right click on a block) · `use ITEM PLAYER` · `eat ITEM PLAYER` · `make ITEM N PLAYER` (or `N X Y Z` from a forge) · `hurt PLAYER AMOUNT WHY` · `strike PLAYER CREATURE ITEM` · `shoot ITEM PLAYER` · `land SHOT X Y Z PLAYER` · `open BLOCK X Y Z PLAYER` · `press BUTTON X Y Z PLAYER` · `gate_open|gate_close X Y Z` · `gate_join X Y Z PLAYER` (named like another gate) · `kill KIND X Y Z PLAYER` (`-` when nobody did it) · `harvest CROP X Y Z PLAYER` · `grown SAPLING X Y Z` · `unseal X Y Z PLAYER` · `goal KEY PLAYER` · `death PLAYER WHY` · `leap PLAYER FROMX FROMZ X Y Z` (a place chosen on the map) · `join|leave PLAYER` (both, when somebody changes their name while playing) · `chat PLAYER TEXT` · `dawn|dusk DAY` · `reply TAG ANSWER` · `timer TAG` · `call FROM METHOD ARGS` · `plugin NAME live|gone` · `command NAME PLAYER ARGS` · `key NAME PLAYER` · `screen NAME PLAYER ACT ID VALUE` · `config NAME VALUE` · `defined` (some definition changed, by whichever plugin) · `signal BLOCK X Y Z LEVEL`

## Before it happens

`sdk.listen("before_break before_chat")`, once on `load`, gets you events that come before the deed. Then `sdk.cancel("why")` stops it and tells the player why, and `sdk.change(n, "value")` changes its nth argument:

    if e.is("load") { sdk.listen("before_break before_hurt") }
    if e.is("before_break") && e.arg(0) == "ribwood" { sdk.cancel("This grove is protected.") }
    if e.is("before_hurt") && e.rest(2) == "a long fall" { sdk.change(1, "${e.num(1) / 2.0}") }

| Event | Arguments | Change |
| --- | --- | --- |
| `before_break` | BLOCK X Y Z PLAYER `drops` | 5 to `nothing` |
| `before_place` | BLOCK X Y Z PLAYER | 0, another block |
| `before_touch` | BLOCK X Y Z PLAYER ITEM | |
| `before_use` | ITEM PLAYER, eating too | |
| `before_hurt` | PLAYER AMOUNT WHY | 1, 2 |
| `before_death` | PLAYER WHY `drop` | 2 to `keep` the satchel; stopped, they stay up with 1 health |
| `before_strike` | PLAYER CREATURE ITEM AMOUNT | 3 |
| `before_make` | ITEM COUNT PLAYER RECIPE, by hand | 0, 1 |
| `before_pick` | PLAYER ITEM COUNT X Y Z | |
| `before_toss` | PLAYER ITEM | |
| `before_chat` | PLAYER TEXT | 1 |
| `before_spawn` | KIND X Y Z SCALE, for creatures that come by themselves | all |
| `before_explode` | X Y Z RADIUS | all |

A gate nobody listens at costs nothing.

**World events**: `defevent NAME warn=10 peak=60 fade=10 sky=RRGGBB tint=0.6 dim=0.5 fog=0.5 mobs=clot,siphon pace=5 say=Words_like_this end_say= chance=0.1 at=0.3` adds one; `event NAME` starts it. Every event, the game's own too, tells you `event NAME warning|peak|end`. Bosses tell you `boss NAME wakes|phase N|slain X Y Z|leaves`, and a Red Hour someone lived through, `vigil PLAYER`.

## Doing and asking

`sdk.run("command")` takes any game command, several on separate lines; `bcraft help` lists them. `sdk.get("command")` returns the answer at once:

    let r = sdk.get("unit 10 64 -3")          // ok crusher power=300 busy=true hemite_ore:4
    if sdk.get("take 10 64 -3 coal 1") == "ok 1" { sdk.run("say burning") }

Commands sent earlier have happened by the time you read anything, so you always see your own changes.

**Reading**: `sdk.block_at(x, y, z)` and `sdk.id_of("name")` are nearly free. So are `px() py() pz()`, `look_x()..`, `time()`, `daylight()`, `health()`, `creatures()`, `players()`. `sdk.solid(id)`, `sdk.open(id)` and `sdk.glow_of(id)` describe blocks. `sdk.biome(x, z)` is the name of the country there.

**Everyone, not just the first player**: `sdk.everyone()` and `sdk.player("name")` give a `Player`: `at`, `eye()`, `look`, `v`, `health`, `food`, `warmth`, `stamina`, `sneaking`, `grounded`, `creative`, `held()`, `count("item")`. Events name their player; act on that one with `as NAME COMMAND`, or your plugin will only work for whoever joined first.

**Creatures**: `sdk.creatures_near(at, reach)` lists them, nearest first, each with an `id` you can act on.

**Light**: `sdk.light(x, y, z)` answers `(0 to 15, under the sky or not)`.

**A block of your own that people click**: `defblock altar touch=yes` keeps what they hold in their hand, so `touch altar X Y Z PLAYER ITEM` is yours alone; sneaking still builds against it. `tier=3` is the tool it takes to bring it home.

**Aiming**: `sdk.ray(from, toward, reach)` finds the first solid block, the side it was hit on and the point; `sdk.ray_creature(...)` the first creature. Positions are `sdk.V` with `add sub mul dot len unit text`.

**Creatures** are one line: `defmob emberwolf build=beast behavior=pack color=2a2026 accent=ff7a30 glow=0.6 hp=30 speed=4.8 size=1.1 damage=9 hostile=yes hunts=yes haunt=sand hours=night herd=3 drop=coal`. `build=` is the body, `behavior=` what it does, and any of one goes with any of the other:
`like=KIND` starts from another kind and changes only what you say, body and habits included. `home=goldwood,caves:rare` puts it in the cast of those places instead of a `haunt=`: `:uncommon` and `:rare` make it scarcer, `surface` is every biome, and `cast [PLACE]` lists who lives somewhere. `hours=dusk` is dawn and dusk.

| `build=` | | `behavior=` | |
| --- | --- | --- | --- |
| `strider` | tall grazer with a crest | `graze` | herds, feeds, bolts together |
| `beast` | lean hunter | `pack` | hunts in company, from several sides |
| `giant` | a walking hill | `garden` | plants glowcaps, shelters `prey` |
| `biped` | hunched, long-armed | `steal` | takes from a satchel and runs |
| `wader` | stilts and a spear beak | `fish` | waits in the shallows, stabs |
| `stilt` | six high-kneed legs | `stalk` | moves only while unwatched |
| `blob` | jelly; a lamp if harmless | `wander` | strolls; chases if `hostile` |
| `serpent` | three plaited strands | `circle` | rings its prey, then lunges |
| `crawler` | plated, many legs | `march` | walks in single file |
| `roller` | plated wheel | `roll` | shuts, rolls, shrugs off blows |
| `burrower` | digger with a petal mouth | `ambush` | travels under soft ground |
| `kite` | flying hunter | `drain` | drinks warmth |
| `bell` | floating bell | `toll` | rings for every hunter in earshot |
| `bird` | small flier | `flock` | takes off as one |
| `swimmer` | lantern fish | `leap` | schools and jumps |

`haunt=` (`meadow sand frost land ichor cave`), `hours=`, `weight=` and `herd=` make it turn up by itself; without a haunt it only comes when spawned. `hunts=yes` eats whatever is `prey=yes`. `pose RADIUS sleep` holds creatures nearby still in a pose, for scenes and statues.

**Light and shape**: `sdk.run("fx beam 1 2 3 4 5 6 ff3355")`, and `flow`, `helix`, `ring`, `orb`, `implode`, `sigil`, `item`. `secs=` is how long, `size=` the thickness or radius, `face=X,Y,Z` turns a flat shape, and showing the same `key=` again replaces it, which is how something lasts: show it for 2 seconds, once a second.

**One creature, one player**: `mob ID hurt|mend|push|go|slow|tame|gone` acts on a creature. `as NAME` with `spend ITEM N` (all or nothing), `give`, `mend 5`, `shield 20`, `launch`, `tp`, `dig X Y Z TIER` acts for a player. `strike PLAYER CREATURE ITEM` tells you who hit what with what. `tell TEXT` speaks to that player alone. What `mob ID hurt` kills under `as NAME` counts as theirs in the `kill` event, and blocks broken by `dig` arrive as `break ... PLAYER dig`, so you can tell your own work from theirs. `drop X Y Z ITEM N` leaves things lying.

**What becomes what**: `sdk.ways()` lists every recipe, machine, drop and find there is, other plugins' too: `need` and `out` with their counts, `at` the block to break or work at, and `kind`, which is `made`, `broke` (what is left of the block `at`), `luck` (an extra now and then from the same work or block) or `wild` (from the land). Prices, quests and recipe books for all items follow from it. Ask again on the event `defined`.

**Texture packs**: a block or item goes by its name when a player wears a texture pack. Say what it resembles with `defblock spring pack=prismarine_bricks,stone_bricks` or `defitem salve pack=slime_ball`: file names from such packs, best first. Without a pack they do nothing.

**Brands**: a word on one particular item: an enchantment, a spell in a wand, an owner. `defbrand frost label=frostbound color=8fd8ff`, then `as NAME brand frost hemite_blade` brands what is in hand and `give hemite_blade#frost` makes one. The brand stays with the item everywhere, saves included; `p.held()` reads `hemite_blade#frost`, `p.tool()` and `p.brand()` the halves. What it does is up to you.

**Words**: they show beside the pointer when someone looks at the item in their satchel. `deflore hemite_blade Cut from the vein of something that still sleeps.` says something about an item, `deflore hemite_blade#frost ...` about one brand of it, up to 300 letters. No words takes them away.

**One particular item**: `let n = p.number("rune")` brands what is in hand and gives it a number no other item has, `rune~17`. `sdk.keep_on(sdk.of_item(n), "charge", "40")` then keeps anything about that one item, through boxes, deaths and saves, and `sdk.kept_on(sdk.of_item(p.brand()), "charge")` reads it back when someone holds it.

**Emotes**: `defemote nod secs=1 keys=0:head=0,0,0|0.5:head=30,0,0|1:head=0,0,0` adds one that anyone may then play with `/emote nod`, and `as NAME emote nod` plays it for them. Everyone sees it, on top of whatever that person is doing; walking off ends it. `keys=` is a list of `TIME:JOINT=ANGLES/JOINT=ANGLES`, parted by `|`; a joint is only moved by the times that name it. Joints with three angles, in degrees (lean forward, turn, tilt): `hips chest head`; for `arm_l arm_r` it is raise forward, out to the side, twist. With one: `elbow_l elbow_r wrist_l wrist_r grip_l grip_r`. In pixels of the skin, of which a person is about 32 tall: `lift side fore` move the hips, and `foot_l foot_r` take across, up, forward and toe angle from the hips. `loop=0.3` plays on from there until stopped; `stay=yes` holds the last pose. `emote` alone lists them, `emote stop` ends one.

**What an item says about itself**: `sdk.facts("worth", all)` with a list of `(item, short text)` puts "worth 64" beside the name of every item in the list, wherever a player points at it; say it again when it changes. For one particular item that is always changing, `sdk.gauge("store~17", 0.4, "25 600 of iron")` draws a bar under its picture and adds the line, on every screen that shows it, within half a second; `sdk.gauge("store~17", -1.0, "")` takes both away. Gauges are not saved: set them again when your plugin starts, from what you kept about the item.

**On the map**: `marker KEY X Z RRGGBB icon=tower A label` puts a sign on everyone's map, and showing the same KEY again moves it, as often as you like; `marker KEY` takes it down. Icons: `pin home star flag tower gate leaf pick heart gem boat skull`. `as NAME waypoint add den ~ ~ ~ color=46d6c8 icon=home` gives one player a waypoint with a beacon over it. A world may forbid maps (`rule map off`), so never let a marker be the only way to learn something.

## Gifts: what a body can do

A thing can let whoever has it fly, walk on liquid or step up blocks. That is data, not code, and it answers the player's keys at once however far away the server is, because their own game knows these nine gifts and works them out itself:

    defitem gale_boots kind=armor slot=feet power=1 gifts=fast:1.6,step:1        // armor gives while worn
    defitem reed_charm color=88ccaa gifts=tread when=carried                     // anywhere in the satchel
    defitem lift_rod color=ffd080 gifts=fly:1.5,soft when=held                   // only in hand

| Gift | Does | Usual | Most |
| --- | --- | --- | --- |
| `fly` | tap jump twice to take off, again to land; the number is the speed | 1 | 3 |
| `fast` | walking and running speed, times this | 1.5 | 3 |
| `step` | walks up ledges this high without a jump | 1.02 | 2.05 |
| `tread` | walks on liquid; sneak to sink | | |
| `spring` | height of a jump, times this | 2 | 6 |
| `soft` | no fall hurts | | |
| `breathe` | air never runs out | | |
| `pull` | dropped things come from this far | 5 | 16 |
| `ward` | hostile creatures are held off at this distance | 4 | 12 |

The strongest of each counts, they don't add up. `p.gift("fly,soft", 10.0)` lends them for ten seconds, which is how a gift can cost something: lend three seconds at a time, every two, for as long as they can pay. `rule gifts off` ends all of them on a server that wants none.

## Aims: what a tool means

A tool can mean more than the block it points at: a wall of nine, a ball, a vein of ore. Say so in its definition, and everyone who holds it sees those blocks outlined before they click, with no delay however far away the server is:

    defitem maul kind=tool tier=3 power=4 aim=wall:1,digs           // three by three, and digging takes all nine
    defitem vein_pick kind=tool tier=2 power=3 aim=vein:4,digs      // a whole vein
    defitem shaper color=c0a0ff aim=ball:2,same                     // only shows; what happens is up to you

An aim is `SHAPE:REACH:DEPTH`, then `same` for only blocks like the one pointed at, and `digs`. Shapes: `box` (reach to 3), `ball`, `wall` (along the side they see), `floor`, `vein` (to 4) and `line` (to 16, going in); `wall` and `floor` go up to 6 deep. Never more than 512 blocks. Other people's land is left out. A dig takes the time of the block pointed at, costs the tool one use a block, leaves out machines, anything too hard for it and anything much harder than what it is digging, and what falls lies in one heap. Sneak to take just one.

Change it while they hold it, and read what they mean when they click:

    p.set_aim("ball:${charge}")                          // until they hold something else
    if p.aimed() is .Some(a) { for (x, y, z) in a.cells { ... } }

## Pictures

A PNG in `plugins/NAME/textures/` is `NAME/FILE` in any definition. Everyone gets it over the wire the first time and from their own disk after that; save the picture and it changes on every screen, without a rebuild.

    namespace lantern

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") {
            sdk.run("defblock lantern_wall texture=lantern/bricks")
            sdk.run("defblock lantern_box top=lantern/lid side=lantern/glass bottom=lantern/lid glow=12 clear=yes")
            sdk.run("defitem lantern_wick color=ffcf70 texture=lantern/wick")
        }
    }

Square, any size up to 512; 16 to 128 is plenty. `clear=yes` lets light and sight through see-through pixels. Until a picture arrives, or if it is missing, the block shows what its `paint=`, `base=` and `accent=` say. A file may be 1 MB, and everything on a server together 48 MB.

## Models: shapes of your own

A model is boxes in named parts. One line says one part, and a block, an item or a creature wears it with `model=NAME`:

```
defmodel mill base skin=ribplank box=1,0,1,15,3,15 box=5,3,5,11,18,11/skin=bonebrick
defmodel mill hub on=base at=8,16,4 turn=z:90 skin=metal box=6,14,2,10,18,6/color=c0a060
defmodel mill vane on=hub at=8,16,4 skin=cloth color=d04040 box=9,20,3.6,14,31,4.4 box=2,1,3.6,7,12,4.4
defblock mill model=mill paint=wood turns=yes
```

- **Numbers** are sixteenths of a block. A block fills 0 to 16 each way: x runs east, y up, z south, and the front looks north, toward low z. A creature stands on y 0 at x 8, z 8. A tool is held by its lower end. Boxes may reach from -16 to 32.
- **A box** is `box=X,Y,Z,X,Y,Z`, two opposite corners, with `/tilt=AXIS:DEGREES` to turn it about its own middle, and `/skin=`, `/color=` and `/glow=` when it differs from its part. A box with no thickness is a sheet.
- **`skin=`** is a picture of yours (`PLUGIN/NAME`, sixteen sixteenths across), a block's name, or one of `metal horn leather cloth wrap soft`, which take `color=RRGGBB`.
- **Parts move**: `turn=y:90` (degrees a second), `swing=x:30:2` (thirty degrees each way, twice a second), or `slide=y:4:1` (four sixteenths each way). A third number after `swing` or `slide`, from 0 to 1, is where in the round it begins: two legs are `0` and `0.5`. They move about `at=X,Y,Z`.
- **`on=PART`** makes a part ride on an earlier one. For two movements at once, put one part on another; a part without boxes is only a joint.
- **`when=`** is `always`, `busy` (a machine at work, a creature after someone), `walk` (in step with its feet) or `look` (turns with the head, without `turn` or `swing`).

**Have a block model in the common JSON form already?** `bcraft model bench.json skin=ribplank iron=metal` prints it as a `defmodel` line: `skin=` is for every box, `KEY=` for those that wear that picture. It copies no pictures.

For an animal, `defbody` (see Bodies of your own) is mostly the better choice: it knows how to walk, flap and nod, and is drawn with the herd. A creature wears a body or a model, whichever was said last.

Say a part again to replace it, also while people play. Limits: 24 parts and 96 boxes in a model, eight parts deep, 500 models and 12,000 boxes in all. What stands still costs nothing each frame; what moves is worked out anew, so keep hundreds of moving blocks to a few boxes each. A block with a model is walked on as a whole block. For stairs, slabs and other shapes with their own footing use `shape=` or `boxes=` (see Block looks).

## Commands, keys and screens

    namespace smithy

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") {
            sdk.command("smith", "guest", "opens the smith's counter")
            sdk.key("counter", "k", "The smith's counter")
        }
        if e.is("command") && e.arg(0) == "smith" { open_counter(e.arg(1)) }
        if e.is("key") && e.arg(0) == "counter" { open_counter(e.arg(1)) }
        if e.is("screen") && e.arg(0) == "counter" && e.arg(2) == "press" && e.arg(3) == "buy" {
            if sdk.player(e.arg(1)) is .Some(p) {
                let word = if p.take("coal", 4) { "Mind the edge, ${e.field("name")}." } else { "Four coal, or no blade." }
                let _ = p.give("bone_blade", if word.starts_with("Mind") { 1 } else { 0 })
                sdk.hide(p.name, "counter")
                p.tell(word)
            }
        }
    }

    fn open_counter(who: str) needs { sdk.Game } {
        let _ = sdk.show(who, "counter", """
            title "The smith's counter"
            text "Four coal buys a blade." color=ffcf9a
            input name "What should I call you?" value=${sdk.quote(who)}
            row
                button buy "Buy" icon=bone_blade tone=ember
                button leave "Leave" tone=quiet
            """)
    }

`sdk.command(name, role, about)` adds a command for everyone of that role or higher: `guest`, `operator`, `admin`, `owner`. It arrives as `command NAME PLAYER ARGS...`. PLAYER is empty when the words come from the server's own console, which may do anything. `sdk.answer(text)` is what they are told, `sdk.cancel(why)` an error. `sdk.key(name, key, about)` arrives as `key NAME PLAYER`. A player who wants another key writes `smithy:counter = j` in `keys.conf` beside their worlds.

`sdk.show(player, name, page)` opens a screen, or changes the one they are looking at; what they typed stays. `sdk.pin(player, name, place, page)` keeps a small panel at `top-left`, `top`, `top-right`, `left`, `right`, `bottom-left`, `bottom` or `bottom-right`. `sdk.hide` and an empty pin take them away. What a player does arrives as `screen NAME PLAYER press|pick|change|enter|close ID VALUE`, and `e.field("ID")` is what any field held at that moment.

A page is one thing a line: what it is, an id if it can be used, a text in quotes, then options. What is indented belongs to the line above.

| Line | Shows |
| --- | --- |
| `page width=460` | how wide it is, first of all |
| `title "T"`, `text "T" size= color= align=center` | words, wrapped to fit |
| `button ID "T" tone=ember\|quiet\|danger icon=ITEM` | `press` |
| `row` | what is indented, side by side |
| `slots 8` with `slot ID ITEM:COUNT` in it | items as in the satchel, that many across (they shrink to fit), with the game's own note beside the pointer; `press` with `left` or `right` |
| `list ID height=160` with `item ID "T" icon= note= chosen=yes` | a list that scrolls, `pick` |
| `bar 0.4 "T" color=` | how full something is |
| `input ID "hint" value=` | a line to type in, `enter` |
| `toggle ID "T" value=yes`, `slider ID "T" value= from= to= step=`, `choice ID "a\|b\|c" value=` | `change` |
| `image PLUGIN/PICTURE w= h=`, `line`, `space 8` | |

Pages take the player's theme, dark or light, by themselves: leave `color=` out unless it means something, since a color that would be hard to read on the glass is moved toward the color of words. One `tone=ember` button to a page, for the thing it is for.

Text that came from a player goes through `sdk.quote`. The game writes above every page which plugin it is from.

## Things you can hold on to

    namespace shepherd

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") { sdk.command("flock", "operator", "brings three gentle creatures that stay with you"); sdk.every(4.0, "call") }
        if e.is("command") && e.arg(0) == "flock" {
            let .Some(p) = sdk.player(e.arg(1)) else { return }
            for id in sdk.spawn("loper", p.at, 3) { if sdk.creature(id) is .Some(c) { c.tame(true); c.keep("of", p.name) } }
            sdk.answer("They will come when they have wandered off.")
        }
        if e.is("timer") && e.arg(0) == "call" {
            for p in sdk.everyone() { for c in sdk.creatures_near(p.at, 40.0) {
                if c.kept("of") == p.name && c.at.sub(p.at).len() > 12.0 { c.go(p.at, 4.0) }
            } }
        }
    }

A **`Player`** can `give take hurt mend shield move_to launch effect tell keep kept`, and `aim(reach)` and `aim_creature(reach)` say what they look at. `take` is all or nothing. A **`Creature`** can `hurt mend push go slow tame move_to remove keep kept`. `sdk.spawn` answers with ids; `sdk.creature(id)` is `.None` once it is gone.

`sdk.machine(x, y, z)` reads a machine or a chest as it is now: `block`, `power`, `busy`, `slots`, `count("item")`. `sdk.area(x0, y0, z0, x1, y1, z1)` reads up to 200,000 blocks in one go, then `at(x, y, z)` and `count("block")` cost nothing. `sdk.find_blocks("name", x, y, z, reach, most)` lists places, nearest first.

## Where your things turn up

    namespace starlight

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") {
            sdk.run("defblock starbell shape=plant paint=plant base=3a4a78 accent=f0e8a0 glow=6")
            sdk.run("defitem star_lamp color=f0e8a0")
            sdk.run("deflore star_lamp It hums when the sky is clear.")
            let _ = sdk.wild("starbell", "any", 4)                    // stands about on ground people walk
            let _ = sdk.drops("clot", "star_lamp", 5.0)               // five in a hundred leave one
            let _ = sdk.treasure("any", "star_lamp", 1, 1, 3)         // and ruins hold it
        }
        if e.is("join") { for p in sdk.everyone() { if p.name == e.arg(0) {
            let _ = p.hand("star_lamp", 1)                            // what they held goes to the satchel
            let _ = p.set_before("starbell", 1)                       // stands three steps ahead of them
        } } }
    }

Each answers `false` when something in it doesn't exist. `sdk.strew("starbell", "moor,rime", 0.2)` is for whole lands: it puts the block on ground made from now on. As commands these are `bestow` (`bestow list` shows what is out there, `bestow forget ITEM` ends it), `defloot` and `defscatter`.

## The land itself

    namespace cairnfield

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") {
            sdk.run("defblock cairnstone paint=cobble base=6c6470 accent=b9a7c4")
            sdk.run("defform cairn base 0 0 0 cairnstone 1 0 0 cairnstone 0 0 1 cairnstone 1 0 1 cairnstone")
            sdk.run("defform cairn top 0 1 0 cairnstone 0 2 0 cairnstone")
            sdk.run("defscatter form:cairn in=moor chance=0.05")
            sdk.run("defscatter cairnstone in=moor,rime chance=0.3 many=2 size=3")
        }
    }

`defscatter BLOCK` puts a block on the ground as chunks are made: `in=` names biomes (`biome list`; `in=moor,singing_reef`), `on=` the block beneath, `chance=` the part of chunks that get any, `many=` groups in one, `size=` blocks in a group, `tall=` how high they stack, `low= high=` the heights they keep to; `sunk=yes` replaces the ground instead. `defform NAME PART X Y Z BLOCK ...` draws a structure around its foot, in as many parts as you like, `defscatter form:NAME` strews it, and `form NAME X Y Z` builds one now. Ground that exists already stays as it is. Ores are `defvein`. A creature with `haunt=meadow in=moor,rime` turns up by itself in those lands only.

## Settings

    Mod {
        name: "Tides"
        options: ["height 1..12 4 how far the water comes up", "storms on|off on", "greeting text Welcome what new people read"]
    }

    namespace tides

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("join") { sdk.tell(e.arg(0), sdk.setting("greeting")) }
        if e.is("config") && e.arg(0) == "height" { sdk.run("say The tide now rises ${sdk.setting_num("height")} blocks.") }
        if e.is("dusk") && sdk.setting_on("storms") { sdk.run("say The wind picks up.") }
    }

An option is a name, what it takes (`1..12`, `a|b|c` or `text`), its usual value, and what it does. An admin sets it with `/plugin settings`, a screen for every plugin; with `plugin config tides height 6`; or by hand in `config/tides.conf`, which is read again as soon as it is saved. `sdk.setting(name)` is always a value the option takes, and `config NAME VALUE` tells you when one changed. One that changed before your plugin was running is told right after `load`.

## Remembering

There are no globals: a plugin starts afresh at every event, which is why it can be swapped at any moment. What it knows is kept for it, saved with the world:

    sdk.keep("price", "40")                                     // for the world
    let p = sdk.kept("price")                                   // empty if there is none
    sdk.keep_on(sdk.of_player("ada"), "gold", "12")             // for one player
    sdk.keep_on(sdk.of_block(3, 64, -2), "owner", "ada")        // goes when that block changes
    let n = sdk.kept_num(sdk.of_player("ada"), "gold", 0.0)

`sdk.of_creature(id)` lasts until the world closes. A value is any text up to a megabyte. `sdk.kept_keys(owner)` lists yours, and `sdk.kept_by("foundry", owner, key)` reads another plugin's.

### Places in the underworld

The underworld's middle is at x = 155,648. Until version 0.2.0 it was at 32,768, where the surface now reaches. So a plugin written before then that has such a number in its code must add 122,880 to it: a place counts as below from x = 139,264 on.

What it kept is moved for you when an older world is opened: everything kept on a block, and every value or key that holds a whole place, three numbers in a row such as `32775 64 -2`. An `x` kept alone stays as it was, since nothing says that it is one.

People go on seeing and typing the old numbers. What you `tell` with a whole place in it is shown that way by itself, and a command somebody types below reaches you with the true ones. Only an x you show alone needs 122,880 taken off.

For things looked at every tick, `sdk.store(i, number)` and `sdk.load(i)` are 64 numbers that cost nothing to read.

## Timers

    if e.is("load") { sdk.every(5.0, "pulse") }          // the same tag twice is one timer
    if e.is("timer") && e.arg(0) == "pulse" { sdk.run("say beep") }

`sdk.after(2.5, "boom 3 4")` rings once, as `timer boom 3 4`. `sdk.stop_timer(tag)` ends either.

## Plugins and other plugins

**Call one.** It gets `call FROM METHOD ARGS...` and answers:

    // in ya_base
    if e.is("call") && e.arg(1) == "double" { sdk.answer("${e.int(2) * 2}") }
    // anywhere else
    let r = sdk.call("ya_base", "double", ["21"])          // 42, or `error: ...` if it isn't running

**Borrow its code.** Whoever lists you in `needs` can use what is in your `api/` folder as `NAME_api.thing`. Editing it rebuilds them too.

**Tell everyone.** `sdk.emit("foundry:built", ["crusher"])` reaches every other plugin as an event of that name.

**Let others have a say.** `sdk.consult("foundry:price", ["crusher", "40"])` asks each plugin that called `sdk.listen("foundry:price")`. They may `sdk.change(1, "35")` or `sdk.cancel("sold out")`. You get the arguments back, or `.None`.

`sdk.plugins()` names what is running and `sdk.version("foundry")` its version.

## When a plugin goes away

Take a plugin out of `plugins/` and nothing it brought is lost. Its blocks and items fall asleep: they look like a crate in their own colors, say "asleep until NAME is back", do nothing, and keep their name, their wear and everything stored in them. A broken one gives itself, so it can be carried and put back. Its recipes, ores, loot, goals, facts, songs and events rest too, and its creatures turn tame. Its crops and its written sounds go on as they are, since the game needs nothing of the plugin for those. Put the plugin back, even months later, and all of it wakes in place. This also covers a plugin removed while the server was off.

You need to do nothing for this: the game knows which plugin wrote each definition. It also looks after an edited plugin. What the version before defined when it loaded and the new one doesn't goes to sleep, so a recipe you changed or a block you deleted from the code is not left lying about. Define it again and it wakes. For that to work, define things on `load`, every time.

The mark is an option at the end of the line, `asleep=PLUGIN`, and saying the line again without it wakes the thing. What a plugin repaints of the game's own stays as the plugin left it.

## Factories

These need no code: `defmachine`, `defprocess`, `defwire`, `defpipe`, `defvein`, `defitem`. See `plugins/foundry.blood`. Ore of your own takes two lines, with a choice of shapes and biomes: [ORES.md](ORES.md).

## Vehicles

`defvehicle wisp drive=skiff seats=2 speed=14 turn=2.4 color=334455 accent=88ffcc` makes a new one, and the item that sets it down for `recipe` to make. `drive=` is `skiff` (liquid), `cart` (rails, with `hold=` slots for cargo), `walker` (legs) or `ship` (built of blocks). `park wisp X Y Z` puts one in the world, `vehicles` lists them with their ids and cargo, and `as NAME board ID` seats someone.

Lines and trains: `rail X Y Z to X Y Z [bridge] [tunnel] [powered] [climb]` lays a line and answers with what it took, `rail undo` takes it back, `trains` and `stations` list what runs and where it stops, and `route TRAIN Mill full, Quarry 10` gives one a timetable. Rails also come and go with `set` and `line`. Events and the rest: [RAILS.md](RAILS.md).

## Fighting

This is data too. `defshot` makes something that flies, `defitem` something that sends it, and any of them can carry an effect:

    defshot thorn speed=45 power=9 pierce=1 trail=88ff66 effect=bleeding:4 item=thorn
    defitem thorn color=88ff66 shoots=thorn                                  // ammunition for any bow
    defitem thorn_bow kind=bow power=1.3 pace=0.6 life=300 shoots=thorn      // or a bow that takes only this
    defitem bark_helm kind=armor slot=head power=3 warm=6 life=200 set=bark
    defset bark effect=regrowth:1:0.5 guard=4                                // with all four pieces on
    defmob spitter build=biped hostile=yes shoots=thorn wind=0.6             // warns for 0.6 s, then shoots

A shot can also be `blast=3`, `grapple=yes` or `orb=yes`. `effect burning 5 1 X Y Z 4` touches everyone and everything within 4 blocks; `shoot thorn X Y Z DX DY DZ` fires from anywhere. The `land` event is the place for what your own arrows do. Players only hurt each other after `rule pvp on`.

## Liquids, falling and fire

**Liquids** run by themselves: `defblock tar shape=liquid paint=liquid base=201018 flow=3 thick=25` spreads three blocks, a step every 25 sixtieths of a second (`renews=yes` heals gaps between sources, `paint=clear` can be seen through) and gets a `tar_pail`. `defmeet tar lymph scab` turns tar that touches lymph into scab. `falls=yes` makes a block drop when unsupported and `burns=0..100` says how fire takes it; `ignite X Y Z` lights one.

## Block looks

`defblock NAME paint=KIND base=RRGGBB accent=RRGGBB`. Kinds: `stone moss turf soil bark rings leaf ore glass liquid plant brick glow plank marble sand scales weave metal crystal fungus coral mud runes circuit snow vent thatch mosaic slate cobble hide crate web clear hang flame flesh vein strand bone stain ashlar tile`. `base` is the main color; `accent` is the veins, grain, gems or light. `plant fungus coral crystal` also grow as standing shapes with `shape=plant`. Relief and shine come with the kind.

## Shaped blocks

Any block can come in any of the game's shapes. `of=` borrows another block's looks and hardness, and `trim=` names a second material (or a color) for the parts that have one: hinges, cushions, the cage of a lamp.

    defblock saltstair of=bonebrick shape=stairs
    defblock saltdoor paint=plank base=c8d8e0 accent=6a7c88 shape=door trim=brass
    defblock saltstool boxes=2,7,2,14,9,14/3,0,3,5,7,5/11,0,3,13,7,5/3,0,11,5,7,13/11,0,11,13,7,13 of=ribplank use=sit

Shapes: slab stairs roof arch wall fence gate pane window bars post pillar door trapdoor ladder carpet table chair bench shelf books sign lantern full. They turn, join, open, seat people and take writing with nothing more to do.

`boxes=` is a model of your own: `x0,y0,z0,x1,y1,z1` for each box, in sixteenths of a block, with `/` between boxes. With `turns=yes` it faces whoever places it; `solid=no` lets people walk through, and `use=sit` makes it a seat. Your own pictures go on shapes and models as on whole blocks, with `texture=` or `top= side= bottom=`, and `trim=PLUGIN/NAME` for the boxes marked with a `t` (`2,7,2,14,9,14t`): each side of a box shows the part of the picture it covers.

A block name can say how the block stands, wherever a command takes one: `set 4 70 9 saltstair@east_top`, `fill ... ribplank_slab@top`, `ribplank_door@north_open_top`, `ember_lantern@floor`. `get` answers the same way.

`select`, `copy`, `cut`, `paste`, `rotate`, `mirror`, `replace`, `undo` and `redo` work for plugins as they do for people. A plugin shares its history with the first player, so they can undo what it built. `sign X Y Z TEXT` writes on a sign, with `|` between lines.

## Sounds

They are one line each: `defsound gong vol=0.9 range=70 | metal f=98 d=4 hard=0.3 | noise bp=2500 d=0.03 v=0.3`, then `sound gong X Y Z`. `defblock ... sound=wood` gives a block its footsteps, and sounds named `KIND_idle`, `_alert`, `_hurt` and `_death` are a creature's voice. See SOUND.md.

A recording is `sounds/gong.ogg` (Ogg Vorbis or WAV) and `defsound gong range=70 file=NAME/gong`. A song is `music/tide.ogg` and `defmusic NAME/tide for=night,storm title=The_tide loop=yes`; it then comes before the game's own music at those moments, for everyone, and `defmusic NAME/tide off` ends that. Moments: `day dusk night cave under danger red build boss title storm ice far train any`. Players fetch them when they join and keep them, and each can still turn recorded music off. See MUSIC.md.

Everything a sound can do works on a recording: `defsound shepherd_idle file=NAME/hum` is a creature's voice, `loop=1` lets it run on, and it is brought to the loudness of every other sound before `vol=`. Change the file while playing and everyone hears the new one.

## Bodies of your own

A creature can take one of the game's builds, or a body you make from boxes. Each `defbody` line is one part; `on=` hangs it on an earlier part, so it goes where that one goes.

    defbody heron torso box=-4,14,-7,4,20,7 round=yes
    defbody heron neck on=torso box=-1,19,-9,1,31,-7 pivot=0,19,-7 move=nod
    defbody heron beak on=neck box=-1,29,-15,1,30,-9 color=e0b050
    defbody heron leg_l box=-3,0,-1,-1,14,1 move=walk color=e0b050
    defbody heron leg_r box=1,0,-1,3,14,1 move=walk beat=0.5 color=e0b050
    defbody heron wing_l on=torso box=-5,14,-6,-4,20,6 move=flap
    defbody heron wing_r on=torso box=4,14,-6,5,20,6 move=flap
    defmob heron body=heron behavior=graze color=8fa8c8 haunt=meadow in=reedmere

Lengths are sixteenths of a block for `size=1`, the ground is at y 0, and the nose points toward lower z: the same as in most tools for modelling block creatures, so numbers can be copied over.

`move=` says how a part lives, without any code: `walk` (legs, in step with the ground), `flap`, `nod` (dips to feed, lifts when alert), `look`, `wag`, `jaw`, `strike` (when it attacks), `spin`, `bob`, `blink`. `swing=` is how many degrees, `beat=0..1` where in the movement it starts, `pace=` how much faster than usual, `pivot=` the joint, `axis=x|y|z` what it turns about, `turn=x,y,z` how it is turned at rest.

A part is painted `color=base|accent|belly|dark` from the creature's own colors, or `RRGGBB`; `glow=0..1` lights it and `round=yes` makes it a ball. `texture=PLUGIN/NAME` puts your picture on every side. With `uv=U,V` the box is unfolded onto the picture instead, its corner at U,V of a sheet `sheet=64` wide: top and bottom in the first row, then right, front, left and back. A body has up to 48 parts. Saying a part again changes it on every creature at once, and `defbody heron beak gone` removes it.

## Growing things

`defblock sprout shape=plant grows=sprout_tall chance=0.2` turns into the next block now and then, given light. `turns_into=` needs nothing (rust, rot, drying paint). A cell gets its chance about once every 70 seconds near players; `ripen` hurries everything around you.

A whole crop is one line, `defcrop`. It is sown, ripens, drops, turns up wild, shows in `audit` and in what players read under the ring, and everyone who joins sees it:

    defcrop dusk_oat like=lampbean leaf=5a4a7a fruit=ffc0f0 home=goldwood yield=3 food=6      // makes dusk_oat and dusk_oat_seed
    defcrop hookvine way=climb tall=3 bonus=clotjelly:1:0.2 feeds=loper home=moor,chalk_leap   // sown at the foot of climbing poles; home= takes regions and biome names
    defcrop glassfig way=bush keeps=2 picture=me/fig stages=4                               // me/fig_0 to me/fig_3, your own pictures

`home=` takes the four climates `moor`, `goldwood`, `ash` and `rime`, the name of any biome without its "the" and with `_` for spaces (`home=storm_highlands,lantern_fen`), or `realm1`. `way=row` needs a furrow, `climb` a pole in one, `bush` any soil and is picked again and again, `pool` still liquid one block deep (`in=lymph` picks which). `tall=2` makes a row crop two blocks high once it reaches stage `rise=`. It waits while it has less than `light=`, more than `glare=`, or with `thirsty=yes` a dry bed. Every step of growth has a chance of `pace=` each 70 seconds or so. `keeps=no` means it is pulled up whole. `crop NAME X Y Z STAGE` stands one in the world. Events: `place dusk_oat X Y Z WHO`, `harvest ...`, and `gather ...` for a wild one.

## Goals and rules

Give your plugin a chapter in everyone's journal (J), and it teaches itself:

    defchapter tide The tide | What the sea takes, and what it gives back.
    defgoal tide_net chapter=tide on=make:tide_net gift=coal:4 Weave a net | Six splinters and a broodsilk.
    defgoal tide_catch chapter=tide on=kill:glimfin count=5 Five in the net | They leap at dusk.

`on=` is any event and its first word, `make:tide_net`, with commas for "any of these" and `*` for all; or a state: `have:ITEM`, `near:BLOCK`, `region:NAME` (moor, goldwood, ash, rime; ribvault, alveola, scorchgut, gallmere, vitreous, nervewood below), `below:HEIGHT`, `above:HEIGHT`, `realm:N`, `warm:night`, `shelter:night`. An event that names a player counts for them; one with only a place counts for everyone within 56 blocks. Meeting a goal sends `goal KEY PLAYER`, so you can do more than hand over the `gift=`. For a goal of your own kind send it yourself: `as NAME journal done tide_moon`.

Recipes show in the satchel once a player has held one of their ingredients. Add `forge` to a recipe to have it made there, and `secs=` for how long it takes. If your code hands an item out in its own way, `defsource moon_key Ask the tide keeper at low tide` tells players so when they look the item up. `audit` lists items nobody can reach and recipes that make something from nothing; run it when you have added items. `audit moon_key` shows the way to one.

`defrule tides on on|off whether the sea comes in` adds a setting to the world. Read it with `sdk.get("rule tides")`. The world's own are changed the same way: `rule flight_speed 100` slows every flier, `rule map_travel off` lets nobody go to a place by choosing it on the map.

## Signals

Pulses of 0 to 15 that nerve threads carry between levers, gates, muscles and your own blocks. Three `defblock` options join in:

    defblock chime role=signal                           // hears: sends `signal chime X Y Z LEVEL` whenever the pulse on it changes
    defblock chime_lit glow=9 role=signal lit_of=chime   // how chime looks while a pulse is on it
    defblock beacon role=signal flow=out                 // gives: `signal X Y Z LEVEL` sets the pulse it sends to every neighbour
    defblock relay role=signal flow=both                // both: hears as chime does, and gives as beacon does

`signal X Y Z` answers `ok NAME level=N`, `signal X Y Z 0..15` also throws levers and buttons, and `signal X Y Z set=N` picks what a click would (a delay, a rhythm, a note, a mode). Blocks with a front take a direction in `set`, `fill` and `line`: `and_gate:north`, `muscle:up`; without one they face east. The logic runs in ten beats a second, and an event may arrive a beat later. See `plugins/chimes.blood`, and docs/SIGNALS.md for every block.

## Weather and particles

Send `weather`, `wind`, `lightning`, `particle`, `defweather` or `defparticle` like any other command, and listen for `lightning X Y Z`. [WEATHER.md](WEATHER.md) lists every option.

## Animals and food

`defkeep KIND likes=ITEM gives=ITEM every=SECS with=TOOL ride=yes guard=yes` makes any creature one that people can keep: its favorite food tames it, two fed ones have young, and it gives something every so often. Without `with=` it leaves that on the ground. `ride=yes` lets its owner ride it, `guard=yes` makes it fight for them.

Kept creatures are saved, never vanish and don't count against wild ones. They stop having young at 14 of a kind close together and 160 in a world. Those told to graze stay inside walls one block high.

The cook pot is a machine like any other, so `defprocess cook_pot OUT N = ITEM N + ITEM N + ITEM N secs=6` adds a dish. An item with `kind=food` can be eaten and counts toward a varied table.

Events: `tame KIND PLAYER`, `name KIND NAME PLAYER`, `breed KIND X Y Z`, `ride KIND PLAYER`, `eat ITEM PLAYER`, `sleep PLAYER`.

## On a server far away

Anyone who may run commands on a server can change its plugins without touching its disk, and everyone keeps playing. Join the server, and from a shell on your own computer:

    bcraft push plugins/ember --note "warmer"     // ok ember is running, version 4
    bcraft pull ember somewhere/                  // the files as they are there

`push` sends one file or a whole folder and waits to see it run for a second. If it does not compile you get the compiler's lines; if it stops at once you get why; either way the version before it runs on and its files are untouched. Between them, push and pull remember which version you started from. If someone else has changed the plugin since, you are told who, instead of undoing their work.

The commands beneath work from the console, the CLI and programs alike. `plugin help` lists them all:

| Command | Does |
| --- | --- |
| `plugin list` | every plugin, its state, version and author, as JSON |
| `plugin get NAME [PATH]` | its files, or one file in base64 |
| `plugin put NAME [from=REV]`, `plugin edit NAME from=REV` | begin a new version, from nothing or from what is there |
| `plugin file NAME PATH BASE64 ...`, `plugin cut NAME PATH` | add to a file, or leave it out |
| `plugin commit NAME [NOTE]` | build it and say how it went |
| `plugin enable NAME`, `plugin disable NAME` | on and off |
| `plugin remove NAME`, `plugin rollback NAME [REV]` | take it out, or bring an older version back |
| `plugin config NAME [OPTION [VALUE]]`, `plugin settings [NAME]` | what can be set, set it, or see it on your screen |
| `plugin log NAME` | the last ten versions: who, when and why |

Answers start with `ok` or `error`. At the server's own console `commit` answers `ok building`, and `plugin outcome NAME` says how it went.

## Safety and cost

A world has room for 32,000 kinds of block, 24,576 block pictures and 8,000 kinds of item, the game's own and every plugin's together. A player's graphics card holds only the pictures that are in sight, so having many costs little. When one of these is full, the command that wanted more answers with an error that says which; nothing else changes.

Blood gives plugins no way to reach files, the network or other programs, and refuses to compile one that tries. A plugin may not change plugins, operators, bans or passwords. Each runs on a stack of its own; one that traps, crashes, recurses forever, runs for over a second or takes over 512 MB is stopped and the game carries on. The build is walled in as well. `tools/x live` and `tools/x guard` prove each of these. A plugin can still change your world, so read what you install; [SECURITY.md](SECURITY.md) says what the walls don't hold.

Measured while the computer was busy with other work (the worst case; a calm one is several times quicker): an event takes 17 to 55 microseconds for each plugin that hears it, and a question to the game or a call to another plugin 2 to 4. So a plugin that listens to every tick uses 0.03 to 0.1 % of one core. `/plugins cost` shows what each one has used on yours. A saved edit is live in about 0.8 seconds on a calm computer, most of it the compiler.

What reaches a player's computer, and how each thing is limited there, is in [STREAMING.md](STREAMING.md).

**Factories** need no code: machines, belts, shafts, fluids and store networks are all `def` commands. See `docs/FACTORIES.md` and `plugins/foundry.blood`.

## A spell from nothing

A rod that throws a spark, paid for with a power of your own, that sets things alight and can be made stronger. Save each version over the last while the game runs and try it.

**1. Throw something.** `plugins/spark.blood`:

    namespace spark

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") { sdk.run("defitem spark_rod color=ffb040") }
        if e.is("use") && e.arg(0) == "spark_rod" { throw(e.arg(1)) }
    }

    fn throw(who: str) needs { sdk.Game } {
        let .Some(p) = sdk.player(who) else { return }
        let wall = sdk.ray(p.eye(), p.look, 24.0)
        let far = if wall is .Some(h) { h.far } else { 24.0 }
        let end = p.eye().add(p.look.mul(far))
        if sdk.ray_creature(p.eye(), p.look, far) is .Some(c) {
            end = c.middle()
            sdk.run("as $who mob ${c.id} hurt 8")
        }
        let tip = p.eye().add(p.look).sub(sdk.v(0.0, 0.3, 0.0))
        sdk.run("fx beam ${tip.text()} ${end.text()} ffb040 secs=0.3\nburst ${end.text()} ffb040 16")
    }

`give spark_rod 1`, hold it, right-click at something. `use` named the player, `sdk.player` found them, one ray stopped at the wall and a second looked for a creature before it. `as $who` makes the kill theirs. Nothing here mentions "the" player, so it already works for everyone at once.

**2. Make it cost something.** Give each player a power, keep it under their name, and show it. In `on_event`:

    if e.is("load") { sdk.every(1.0, "fill") }
    if e.is("timer") && e.arg(0) == "fill" {
        // Fills at night, under open sky.
        for p in sdk.everyone() {
            let sky = sdk.ray(p.eye(), sdk.v(0.0, 1.0, 0.0), 60.0).is_none()
            if sky && sdk.daylight() < 0.2 { set_power(p.name, power(p.name) + 3.0) } else { set_power(p.name, power(p.name)) }
        }
    }

and two functions. Kept things are saved with the world, and reloading the plugin doesn't touch them:

    fn power(who: str) -> f32 needs { sdk.Game } { sdk.kept_num(sdk.of_player(who), "power", 20.0).to_f32() }

    fn set_power(who: str, n: f32) needs { sdk.Game } {
        let v = if n > 40.0 { 40.0 } else { n }
        let _ = sdk.keep_on(sdk.of_player(who), "power", "$v")
        let _ = sdk.pin(who, "spark", "bottom-right", "bar ${v / 40.0} \"spark ${v.to_i32()}\" color=ffb040")
    }

At the top of `throw`, after finding the player:

    if power(who) < 5.0 { sdk.run("as $who tell The rod is cold."); return }
    set_power(who, power(who) - 5.0)

**3. Let it go on.** A plugin has no memory between events, so anything that takes time is a timer that carries what it needs in its own name, and asks for the next one:

    sdk.after(1.0, "burn ${c.id} 3 $who")          // where the spark hits

    if e.is("timer") && e.arg(0) == "burn" && e.int(2) > 0 {
        if sdk.get("as ${e.arg(3)} mob ${e.arg(1)} hurt 2").starts_with("ok") { sdk.after(1.0, "burn ${e.arg(1)} ${e.int(2) - 1} ${e.arg(3)}") }
    }

The answer to `mob` is an error once the creature is dead or gone, and the chain ends there. A bolt you can watch fly is the same trick twenty times a second.

**4. Make one rod better than another.** A brand is a word on one item. Yours means whatever you read into it:

    sdk.run("defbrand fierce label=fierce color=ff5020")         // on load
    let hurt: i32 = if p.brand() == "fierce" { 20 } else { 8 }        // in throw

`give spark_rod#fierce 1`, or `as NAME brand fierce spark_rod` on the one in their hand, at the end of some ritual.

**The whole of it:**

    namespace spark

    pub fn on_event(e: sdk.Event) needs { sdk.Game } {
        if e.is("load") {
            sdk.run("defitem spark_rod color=ffb040\ndefbrand fierce label=fierce color=ff5020\ndefrecipe spark_rod 1 = splinter 2 + coal 1")
            sdk.every(1.0, "fill")
        }
        if e.is("use") && e.arg(0) == "spark_rod" { throw(e.arg(1)) }
        if e.is("timer") && e.arg(0) == "fill" {
            for p in sdk.everyone() {
                let sky = sdk.ray(p.eye(), sdk.v(0.0, 1.0, 0.0), 60.0).is_none()
                set_power(p.name, power(p.name) + (if sky && sdk.daylight() < 0.2 { 3.0 } else { 0.0 }))
            }
        }
        if e.is("timer") && e.arg(0) == "burn" && e.int(2) > 0 {
            if sdk.get("as ${e.arg(3)} mob ${e.arg(1)} hurt 2").starts_with("ok") { sdk.after(1.0, "burn ${e.arg(1)} ${e.int(2) - 1} ${e.arg(3)}") }
        }
    }

    fn power(who: str) -> f32 needs { sdk.Game } { sdk.kept_num(sdk.of_player(who), "power", 20.0).to_f32() }

    fn set_power(who: str, n: f32) needs { sdk.Game } {
        let v = if n > 40.0 { 40.0 } else { n }
        let _ = sdk.keep_on(sdk.of_player(who), "power", "$v")
        let _ = sdk.pin(who, "spark", "bottom-right", "bar ${v / 40.0} \"spark ${v.to_i32()}\" color=ffb040")
    }

    fn throw(who: str) needs { sdk.Game } {
        let .Some(p) = sdk.player(who) else { return }
        if power(who) < 5.0 { sdk.run("as $who tell The rod is cold."); return }
        set_power(who, power(who) - 5.0)
        let hurt: i32 = if p.brand() == "fierce" { 20 } else { 8 }
        let wall = sdk.ray(p.eye(), p.look, 24.0)
        let far = if wall is .Some(h) { h.far } else { 24.0 }
        let end = p.eye().add(p.look.mul(far))
        if sdk.ray_creature(p.eye(), p.look, far) is .Some(c) {
            end = c.middle()
            sdk.run("as $who mob ${c.id} hurt $hurt")
            sdk.after(1.0, "burn ${c.id} 3 $who")
        }
        let tip = p.eye().add(p.look).sub(sdk.v(0.0, 0.3, 0.0))
        sdk.run("fx beam ${tip.text()} ${end.text()} ffb040 secs=0.3\nburst ${end.text()} ffb040 16")
    }

From here: [plugins/arcana](../plugins/arcana) is the same few ideas a thousand lines on, with an altar that knows its shape (`altar.blood`), spells put together from parts and kept in a brand (`spells.blood`, `bench.blood`), blocks that work on whoever is near (`glyphs.blood`), a familiar (`familiar.blood`) and a book (`book.blood`). Read the red notes in the game to learn what it does. Other plugins can spend its power: put `arcana` in `needs` and call `arcana_api.spend(who, 5)`.

### What a magic mod needed that wasn't there

Arcana was written to find out. Each gap became a feature anyone can use:

| Missing | Now |
| --- | --- |
| Only the first player could be seen | `sdk.everyone()`, `sdk.player(name)`, `sdk.creatures_near` |
| Nothing could aim | `sdk.ray`, `sdk.ray_creature` |
| Nothing could happen later | `sdk.after`, `sdk.every` |
| 64 numbers of memory for a whole plugin | `sdk.keep`, `sdk.keep_on` |
| Puffs, but no lines, circles or floating things | `fx` |
| Every item of a kind was the same | `defbrand`, `brand`, `p.worn()` |
| No acting on one creature or paying with one's own things | `mob ID ...`, `spend`, `mend`, `shield`, `dig`, `pull`, `drop`, `tell` |
| No way to know who hit or ended what | `strike`, and the player in `kill` |
| No screens or bars of a plugin's own | `sdk.show`, `sdk.pin` |
| Blocks couldn't answer a hand without being machines | `touch`, and `before_touch` with `sdk.cancel("")` to keep the click |

Still missing: a plugin can't give a creature a body of its own, or ask whether an item is a tool, a blade or food.
