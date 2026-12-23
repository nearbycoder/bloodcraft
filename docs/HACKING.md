# Working on Bloodcraft

An original voxel sandbox written in [Blood](https://github.com/anomalyco/blood). It shares a genre with Minecraft and can load texture packs a player supplies, but its world, creatures, names, look, systems, sounds and art are its own. Keep it that way: never copy Minecraft's art, sounds, text, creatures or names into the repo.

## Shape

| Where | What |
| --- | --- |
| `core/` | The whole simulation, with no I/O. `Game` (state.blood) is one value. |
| `core/server.blood`, `client.blood`, `wire.blood` | Authority, prediction, protocol. Bytes in, bytes out, so tests run both ends in one process. |
| `core/command.blood` | The command language. Console, CLI, MCP, plugins and companions all send these lines. |
| `core/growth.blood`, `farm.blood` | Random ticks for anything that changes slowly (`random_tick`), and crops. |
| `island/`, `site/live/` | The piece of a world on bloodcraft.app: the generator and mesher as they are, built for the browser, and the page's part in plain JavaScript. `site/live/land.wasm` is built from a *release* (`tools/island build v0.1.0`), because the page promises the land you get in the game you can download; it names that release. So changing the land here needs nothing. After a release: `tools/island build`, `tools/island check`, and `tools/island pictures` if it says a picture is missing. `tools/island try` shows it, `tools/island hands` uses it by mouse, finger and keys in a hidden Chrome. |
| `core/crops.blood` | Every crop after the first eight: one block each, stage in the state bits, four ways of growing. How to add one is at its top; `crops_a.blood` and `crops_b.blood` list them, `game/crops_*_art.blood` draw them, `tools/crop_sheet.sh` shows them. |
| `core/orchard.blood`, `crops_b.blood` | Crops that aren't plain rows: fruit trees, plants on liquid and under roofs, and quirks (waits for a storm, opens at night, bites). `tools/orchard_sheet.sh OUT.png` draws every stage. |
| `core/stride.blood`, `vehicles.blood` | Moving on foot, and driving. Both are predicted: the client replays the same functions. |
| `core/ship.blood`, `ride.blood` | Ships built of blocks, and hands on vehicles. |
| `core/rail*.blood`, `train*.blood`, `engine.blood` | The railway: joins and curves, what each rail does, trains, timetables, posts, and laying a line. See [RAILS.md](RAILS.md). |
| `core/combat.blood`, `shots.blood`, `effects.blood`, `armor.blood` | Blows, things in flight, lasting effects, what is worn. `combat_wire.blood` sends and saves it. |
| `core/tech.blood` | What a factory is made of: machines, units, cells. `tech_run` runs them, `tech_net` joins them, `tech_cmd` defines them. |
| `core/tech_pipe/belt/fluid/spin/store.blood` | Ducts; belts, arms and borers; tanks and tubes; shafts and gears; store networks. |
| `core/tech_look/wire/save.blood` | How machines look from afar, what clients are sent, what a save keeps. Drawn by `game/works.blood`, screens in `game/works_hud.blood`. |
| `core/logic*.blood` | Signals: nodes and nerves, what each organ does, clicks and saves. |
| `core/herd.blood`, `saddle.blood` | Kept creatures. `Mob.tame` hands a creature to `tend`; everything else about it is its `Pet`. A rider's own body moves in `gallop`, so clients predict it like a walk, and the creature is put under them. |
| `core/casts.blood`, `kinds*.blood`, `ways*.blood`, `feet.blood` | Which animal lives in which biome, the kinds in groups, a habit for each, and feet that don't slide. How to add one: docs/ANIMALS.md. |
| `game/animals*.blood`, `pelt.blood` | Their bodies: smooth shapes with fur, wool, feathers or scales. |
| `game/fauna.blood`, `clay.blood`, `herd_shaders.blood` | Drawing them. The game sends only the ribs of each part and a few numbers a facet shape, and the graphics card grows the skins, so a new body costs little however smooth it is. A new kind of shape needs its numbers in one and its corners in the other. Whoever is out of view, behind land or throws no shadow into view is left out: `girth_of` must cover everything a body draws, which a test checks. `bloodcraft --herd` measures 200 of them in a second, without a window. |
| `core/kitchen.blood`, `slumber.blood` | The cook pot's dishes and what a varied table does; sleeping mats and skipping the night. |
| `core/pose.blood`, `stances.blood`, `moves.blood`, `hands.blood` | The body's motion, as pure functions: `witness.blood` boils a player down to a `Cue`, `Poser.step` follows it, `Poser.bones` gives sixteen parts and two grips. Feet lead: a foot on the ground stays where it was put and steps are as long as the speed asks. `hands.blood` is the same arm from inside. |
| `core/watch.blood` | How others are seen: what the server says of each is kept a moment and played back at their own pace, so jitter and a lost packet don't show. |
| `game/person.blood`, `firsthand.blood`, `fingers.blood`, `worn.blood`, `tailor.blood` | Drawing people from their bones: joints that stay closed, your own arms, the fingers around what they hold, armor and held things, and who wears which skin. |
| `core/skin.blood` | How a character looks: picture, build, extra boxes. One table says where each face of each body part lies in the picture; painters and the body's drawing both read it. |
| `looks/` | What a player wears, on their own disk: the watched file, undo, import, and asking their agent for a look (docs/CHARACTER.md). `game/skins.blood` and `cli/skin_cmd.blood` both use it. The text format is `core/skin_text.blood`, sharing is `core/wardrobe.blood`. |
| `core/*_blocks.blood` | Blocks and items by feature, with chained id ranges. |
| `core/gen.blood`, `realm.blood` | Terrain, a pure function of seed, chunk and registry. Server and client both run it. |
| `core/caves.blood` | Everything hollow under the ground: worms, caverns, lakes, mouths, the deep stone and what glows. One call from `gen.blood`. A worm is walked again in every chunk it may reach, so nothing is cut at a border; use square roots there and not sines, which differ between machines. |
| `core/ores.blood`, `ore_blocks.blood`, `ore_tools.blood` | What lies in the ground and where (`LODES`), metals and what they make, the lode fork and `defvein`. Numbers in docs/ORES.md. |
| `game/` | Window, renderer, HUD, sound, packs, plugin host, network, save files. C lives in `native/`: `host.c` for the window, `net.c` for sockets, `plug.c` for plugins. docs/NETWORK.md covers hosting and joining. |
| `phone/` | The game as an Android and iOS app; its scripts are in `tools/phone/`. Drawing on phones is OpenGL ES 3.0: C files include `gl.h` for OpenGL, and shaders say floats as `1.0`, never `1`, so both accept them. docs/PHONES.md. |
| `game/art*.blood` | Block textures, painted by a shader into two arrays (color, relief). To add a kind: `core/paints.blood`, a function in `art_shader*.blood` guarded by its number, and `drift` in `art.blood`. |
| `game/ore_shader.blood` | Ore, with a fleck shape for each (`FLECK_*`). |
| `game/stock.blood`, `core/pictures.blood` | A block picture has a number, not a layer: `Mesh.pics` lists those a mesh wears, `Stock` counts them, and each gets a layer when first worn. A shader finds it with `texelFetch(book, ivec2(n & 255, n >> 8), 0).r & 65535u`. To draw a block picture yourself, push its number to `stock.wants` before the frame (`Ui.face` does so for you). In the interface, item icons begin at 100,000, pictures from packs at 200,000 and 300,000, and photographs (`wall.blood`) at 400,000. A play can ask whether a part of the window shows anything: `g.lively(name, x0, y0, x1, y1)`. Pack a vertex with `pic_lo`/`pic_hi`. |
| `game/surface_shader.blood` | How textures land on the world: no repeats, bumps, shine. |
| `skin/` | Reads texture packs made for Minecraft Java and fits them to our blocks (docs/PACKS.md). `game/packs.blood` puts them on, `pack_screen.blood` chooses them. |
| `core/farcode.blood`, `game/tunnel.blood`, `far*.blood` | Playing by invite code (docs/ONLINE.md). docs/SECURITY.md says what is guarded and what isn't. |
| `core/aim.blood`, `makings.blood`, `facts.blood`, `figures.blood`, `sleep.blood`, `game/effigies.blood` | What plugins may declare: outlines, ways from item to item, live lines on items, models, and the stand-ins for what a missing plugin made. docs/STREAMING.md says how a client is kept safe from all of it. |
| `sdk/` | What plugins import. |
| `tests/play/` | Scripts for the scripted player (docs/PLAYTEST.md). |
| `server/` | `bloodcraft-server`, the same server as a program with no graphics. `tools/build-server` builds it from this folder, `core/` and the files of `game/` named in `server/files`: when one of those starts using something from another file, add that file there. None of them may use `Win`, `Gl` or `Fast`, and C in them must build against glibc 2.28; a newer system call can be added to `since.h` in `tools/old-libc`. docs/SERVER.md is for the people who run one. |
| `cli/` | `bcraft`: commands, scripts, schematics, plugin templates, MCP server. See docs/TOOLS.md. |
| `core/mates.blood`, `crew_*.blood`, `bestow.blood` | Companions: orders, bodies, paced building, duties, jobs with undo and a log (docs/COMPANIONS.md). A mate is a `Seat` with `helper` set. |
| `agents/`, `game/minds.blood`, `steward.blood` | Who thinks for them. Only `agents/` knows what a Claude or a chat API is; the rest sees one stream of events (docs/AGENTS.md). |
| `plugins/` | Live plugins, a `.blood` file or a folder each. `game/plugins.blood` builds them, `plug_talk.blood` runs them. |

There is always a server. Alone, it runs in your process with no network door. Rules live on the server; the client only guesses at movement, digging, placing and the satchel (`replica = true`, `hunch.blood`) and draws. Change `Game.dig` or `Game.would_place` and both sides follow. State a player must see has to be sent: see *Adding to the wire* below. State a world must keep goes in a named part (`parts.blood`, below); state each player must keep goes in one too, through `player_parts` and `Player.read_part` in `save.blood`. Neither needs a new save version.

A `Stack` carries `wear`. Move stacks with `stack.blood` (`g.stash(mut s)`, `r.click`, `r.pour`, `split`) rather than by copying `item` and `n`, or worn things come out new. `r.most(item)` is how tall a stack gets, and `g.wear_held(1)` uses up what is in hand.

Hurt things through `g.hit_mob(i, power, shove, boon, stagger)` and `g.hit_seat(seat, power, shove, from, boon, why)`, so armor, guarding, dodging and warnings count; `hurt_player` skips all of them and is for falls and the like. A `Boon` is an effect with a length and a strength (`g.p.ails.add(b)`). `brace` in combat.blood runs on both sides because guarding, drawing and dodging change movement: anything else that does must go there or in `stride` and be sent with `put_fight`.
### Adding to the wire

`core/wire.blood` lists every frame. Raise `PROTOCOL` whenever a layout changes, so an older game is told why it can't join instead of reading nonsense. Pick the cheapest way that fits:

- **A fact about a creature or player others see** (a stance, a glow, an emote): pack it into `look` or `more` in `scene.blood`, writing in `mob_look`/`person_look` and reading in `set_mob_look`/`set_look`. Those are deltas, so it costs nothing until it changes. Round anything that changes constantly to a few steps first; something the client can work out from the last two places it was told (speed, gait, facing while walking) needn't be sent at all. If it needs more than the bits left, add a field to `Likeness` and a mask bit in `put_changes` and `get_changes`.
- **A fact about the player themselves**: add it to `put_me` and `take_me`. `lean.blood` sends only the four-byte words that changed, so keep the layout the same length from one time to the next.
- **Something that happens**: a frame of its own. Take a free number (keep a gap from other people's), write it with `begin(mut b, KIND)` .. `end(mut b, at)`, and add a line to `take_frame` on the reading side. Send it only to those near enough to care, from inside `publish` after the `LATE` check if it can be missed, before it if it can't. Frames sent again and again with little changed can be listed in `is_lean`.
- **A file, or anything over a few hundred bytes**: `bundle.blood`. `c.send_file("skin", bytes)`, `c.fetch_file(hash)`, `s.bundles`. Known by hash, sent once, capped, rate limited, and behind the game's own traffic. A new sort of file is one row in `cargo_kinds`.
- **A question with an answer**: `c.request(line)`; see docs/NETWORK.md.

Reading is where a stranger gets in, so: every reader returns `Option<()>` and gives up with `?`; check every id against its table, every count against a limit and every number for range before using it; `get_f` refuses NaN; never subtract, multiply or index with a number from the wire unchecked, because overflow and bad indexes trap and a trap ends everyone's game. `_ => return .None` drops the sender. Ask `s.may(id, power)` when it does something, not when it arrives. Then test the liar as well as the honest: `Sim` in `netsim.blood` joins real clients over links with delay, jitter and a byte limit, and `garbage from the network never joins and never traps` in `net_tests.blood` should cover your frame's number.

To draw a fighting body, read `g.p.poise()` for the player and `Other.poise` for everyone else: which blow, how far through it, charge, draw, guard, dodge and its heading, stagger. Ranges are beside each field in `core/poise.blood`; it never changes how a fight goes.

Definitions (`def...` commands) are logged and replayed to clients in order, which keeps ids equal on both sides. A new kind of definition should be a `def` command.

Meshing never reads the world. `World.nine` copies a chunk and its eight neighbours, and `mesh_nine` works from that copy so it can run on any thread: read state bits with `n.cell(x, y, z)` and light with `s.sky`, `s.lamp`, `s.b[at3(x + PAD, y, z + PAD)]`. Add faces inside its y loop, because `Mesh.cuts` marks where each 16-high section starts. A buried cell is skipped before its shape is looked at.

Anything a step of moving reads or writes lives in `Stride` or `Motion` and goes over the wire with the rest of ME, or the client's replay drifts from the server. `Client.jolt` is the largest correction so far; the tests in `stride_tests.blood` and `vehicle_tests.blood` keep it near nothing with 100 ms of delay each way, so give a new way of moving a case there. A rider's place is a `Perch`: a seat, or `seat = -1` with a place on a deck, which is simulated in the ship's own frame. A ship's hull is a small `World` with its keel at (8, 64, 8), so rays, collisions and meshing work on it unchanged. Ships never turn, which is what keeps that true.

Chunks are generated and meshed by worker threads (`crew.blood`). `Desk.turn` hands out work each frame and installs what comes back, for the client and the server at once; `--shot` and tests do the same work in line instead. `generate_with` and `mesh_nine` may only read what they are given. Changing anything terrain depends on must go through `World.forget`, or chunks still being made with the old rules slip in, and `same_ground` must compare it. Code that puts another client or server in place of the running one must call `gpu.renew(mut desk)`.
- `game/terrain.blood`, `game/native/arena.c`, `core/sight.blood`: every chunk mesh lies in one GPU buffer. Once a frame `u.land.look(vp, eye)` picks the 16-high sections in view that a straight line can reach; then a pass draws a layer with one call: `u.land.draw(SOLID)`, `u.land.draw(LIQUID)`, or `u.land.cast(light_matrix, reach)` for shadows. A new mesh layer is one more entry in `LAYERS`, `Patch.at` and `Patch.n`. The chunk origin reaches a terrain shader as `layout(location=1) in vec4 origin`. The mesher must keep `cuts`, `links` and `sunny` right for anything put in `solid`; `sight_tests.blood` fires rays to prove nothing visible is skipped.
- `core/far.blood`: chunks more than 12 away are only meshes, two or four blocks to a column, made by the crew straight from the seed and the changes the client knows of. The world holds the near ring alone (`near_ring`), so never expect `World.get` to answer for everything on screen. Blocks that are not cubes are left out there. Bit 26 of a terrain vertex lays the texture over a merged face block by block.
- Near chunks are not greedily meshed on purpose: light and corner shading differ on most faces, so of 138,000 faces measured only 13% are evenly lit and joining them in rows would save 7%. Anything worked out from the mesher's scratch (`s.sky`, `s.lamp`) right after a mesh must be done in `do_chore`, on the worker, and come back in `Made`; only GL calls belong in `Gpu.take`.

The belt and vitals are one pane on the satchel's grid (`game/vitals.blood`): eight places of 52 units with 5 between, four tubes above that are each two places wide, and one more row that opens only while armour, effects, air or a mount have something to say. The outline stays a rectangle. Anything else that says how the player is doing is one more `Slice` pushed in `slices` while it matters, never a new bar. Everything drawn near the belt stays above the height `Vitals.draw` answers. How the liquids move is in `game/hud_shader.blood`, and `--shot OUT.png --page hud --size 1920,1680` draws every state over the hardest grounds: look at it, with `--light` too, after a change. For the rest of the screen: `omen_bar` (bosses, events), `Ui.hint` (keys and what they do), `Ui.faded` (small news on glass), `Ui.tell` (large words), `Ui.shroud` (what closes over the view), and `LESSONS` in `hints.blood` for what a new player is taught. Words with only the world behind them go through `Ui.inked`.

Menus are drawn afresh each frame from the parts in `game/widgets.blood`: `u.button`, `u.row`, `u.field`, `u.secret`, `u.slider`, `u.choice`, `u.toggle`, `u.scroll`, `u.confirm`, `u.prompt`. Each takes the `Desk` (pointer, keys, what has focus) and an id nothing else on the screen has. Give sizes in units times `u.s`, and widths from `u.text_width`, `u.wrap` or `u.fit`, so nothing overflows at any size. The main menu is `front.blood` and the one behind Escape `pause.blood`. A screen that belongs in both, as Character does, is a row in `SCREENS` in `extras.blood`. An entry for Escape alone goes in `Pause.entries`. Pages use `fitted` for their surface and `u.nothing`, `u.word_of` and `u.lines` for what is empty, going well or going wrong (`menu_parts.blood`); check them at 150% interface size, where only 853 by 480 units are left. Who may come into a world is a row of `WHO` in `worlds.blood` plus what `Hall.obey` does about it. Anything a button does to a world is a request (`c.request("kick wren")`, answered by `c.answer_to`), and the server checks it whatever the menu shows.

Each list of worlds, picture and copy is a file or two: `worlds_page.blood` is the page, `keepsakes.blood` copies, backs up and puts aside (a deleted world waits seven days in `deleted/`), `wall.blood` holds the pictures, `prospect.blood` maps land nobody has walked. The picture of a world is taken as the pause screen opens and written on leaving. What a link is worth is said in one place, `link_words` in `joining.blood`: change it there when links change, and never let it promise more than NETWORK.md. A rule gets its name, group and unit for people in `RULE_WORDS` in `rules_page.blood`. A way to fail to join gets its next step in `snag_words`.

A key is a row in `BINDS` (`prefs.blood`), asked about with `sh.set.hit(hits, "satchel")`, and can then be changed in Settings. Never test a key number. `tools/x menus` goes through every menu by hand; `tools/x shot OUT.png --title --page servers` draws a page of the main menu, and `--page players` alone one behind Escape.

Controllers and touchscreens fill in the same deeds (`input.blood`, `pad.blood`, [INPUT.md](INPUT.md)), so a page needs to know nothing about them but that a fingertip is wide ([TOUCH.md](TOUCH.md)); to show what to press, use `set.cap("satchel")` and never `key_label`. The satchel (`satchel.blood`, with the moves themselves in `core/satchel.blood`) only ever asks: a new way of moving things is one more `ACT_` number there and a case in its conservation test. The client does the same move on its own copy at once, and again on every word from the server until that has caught up (`hunch.blood`), so a move may touch nothing but the satchel and `g.lid()` (`lid.blood`): the chest, cart or machine that is open, as plain slots. `Client.is_plain_click` says which moves are guessed.

Every place that holds something is drawn by `f.spot(...)` in `slots.blood` with a number of its own, and `f.moves(c)` does the clicking, dragging, sharing out, throwing and flying for all of them: a new screen that shows slots needs nothing else. Buttons there are `f.press`, and both can be reached with the arrows because they register themselves. Colors come from `slot_tones()` by what they mean. The making page (`recipes.blood`) is laid out only when its `stamp` changes; the machine page is `works_hud.blood`, its moving picture and the turning copy with the sides `side_model.blood`, and why it stands still `core/tech_why.blood`, in the order the machine itself would find out. `tests/play/panels.py` opens all of them and takes a picture of each. The console (`console.blood`) reads what may follow a command from `HELP`, so a command written there in the usual form completes itself; a line that holds a secret must be named in `secret`, which keeps it out of the history. News about the player goes to the lower right through `notices.blood`.

World settings are rules (`rules.blood`): add a line to `standard_rules`, read it with `g.rule_on("name")` or `g.rule_num("name")`. They are saved, sent to clients and changed with `rule NAME VALUE`. Multiply damage from creatures by `g.peril()` so difficulty applies.

Anything a player can hold needs a way to get it: `obtain.blood` follows drops, recipes, crops and loot from empty hands and a test names whatever is left over. If your code hands an item out itself, add a line to `told()` there. Goals for the journal are lines in `goals.blood`; they are met by events (`g.events.push("verb what x y z player")`), so a new feature usually needs no more than its event and a goal.

The save file ends in named parts (`parts.blood`). Put new saved state there: a row in `save_parts`, a line in `load_part`, no version bump.

The map (`game/map*.blood`) paints chunks the client already has into 128-block tiles, one texture layer each, and keeps them under `maps/` on the player's own disk. A world that is replaced or edited reaches it through `World.changed`. `map_scan.blood` paints ore as plain stone; keep new hidden things out of it the same way. Waypoints, plugin markers and the dots for people and tame creatures come from the server (`core/marks.blood`), which decides what a player may see. `map stats` prints what the map costs, and `tools/x bench` has a `map` line.

A cell in `w.cells` is a u32: sixteen bits of block id and sixteen of that block's own state (a liquid's level, a fire's heat). A block, an item or a cell is always a u32 in code; frames carry them with `put_cell`/`get_cell` and `put_item`/`get_item`, one to three bytes for common ones. `w.get` gives the id, `w.cell` the lot, and `w.set` takes either. Anything reading `w.cells` directly must mask with `ID`.

Structures (`ruins.blood`) stand in lots 192 blocks square, at most one to a lot and wholly inside it, so a chunk asks one question and draws its own part. Add one with a row in `PLANS`, a line in `raise` and a builder that draws through `Brush` in its own coordinates. A builder may read `land()` and `dice()`, never the blocks another chunk holds. The tests draw every plan whole and in chunks and compare, then walk to each reliquary on foot. Loot tables are in `ruin_loot.blood`; plugins add lines with `defloot`.
Shaped blocks (`shape: .Model`) are boxes in sixteenths, listed in `shape_list.blood`. One id covers every way a block stands; the direction, half and open bit are its state. `r.find_cell("ribplank_stairs@east_top")` and `r.cell_name(cell)` convert, `collides`, `raycast` and `joins_at` understand them, and `dim` marks the ones that stop light. To add a shape, add a `shape_set` line. Their mesh has its own finer vertex format (`shape_mesh.blood`).

Building tools (`build.blood`) record what `World.write` changes while `w.tracing` is on, so any command listed in `UNDOABLE` can be undone. What signs say lives beside the world in `signs.blood`; `game/build_ui.blood` holds the wand's keys, outlines and the writing on signs.

The ground is alive (`flow.blood`, `falls.blood`, `fire.blood`). Any `w.set` on the server wakes the cells around it, and a queue with a budget per step works out what liquid, loose blocks and flames do next. So just set blocks: a hole dug beside a lake fills by itself. A block opts in with `falls`, `burns`, or `shape: .Liquid` with `reach`, `thick`, `renews`. Wood, leaf and plant paints burn unless `burns: FIREPROOF`. Rules `fire` and `liquids` switch them off. `liquid_at` and `current` tell a body what it is in.
Bosses, world events and marked dangers live in `Game.doom`: `events.blood` (events as data), `bosses.blood` (one mind for all three), `hazards.blood` (rings, waves, bolts, beams; call `g.menace`), `lair.blood` (buried halls). A `Kind` with `titan` set is moved there, not by the common brain.

Realms are 32768-wide strips of x (`realm.blood`). f32 positions stay precise enough there.

Realm 1 is the Morrowless, the inside of something vast and long dead. `under.blood` shapes it, `under_growth.blood` puts bones, bridges and growths in it, and `under_life.blood` holds its air, heat and creatures. Ask `organ_at` for the biome, `g.daylight_at(x)` instead of `g.daylight()` for anything that is not the player whose turn it is, and `w.floor_under(r, x, y, z)` for ground, since `w.ground` only finds the highest ledge under the roof. `den_at` in `frame.blood` takes the realm's light from `under_air`. There the warmth meter counts how cool you are.

## Light

`frame.blood` runs the passes, `gfx.blood` holds the quality knobs, and every shader shares one block of values (`Frame` in `light_shaders.blood`), so nobody sets uniforms for the sun, fog or eye. Boxes pushed in `Gpu.gather` are lit, shadowed and fogged for you. A program of your own goes in `Lab.build`; the top of `light_shaders.blood` shows the two lines it needs. Colors in shaders are linear light: square a 0..1 color first. Texture units 0 to 23 are taken: `hg_wire_up` in `gfx.c` lists the frame's by name, 18 and 19 are relief and item pictures (`art.c`), 20 and 21 pack pictures, 22 and 23 for painting. Use 24 and up.

**Textured, moving meshes** (bodies, armor, anything skinned) use the same stream as boxes. `Gl.skin(layer, rgba)` puts a 128 by 128 picture in one of 64 layers, once. Then in `Gpu.gather` push four `corner(mut geo, place, normal, u, v, layer, glow)` a quad, already posed, each frame. Shadows, light, haze, rain, holes where alpha is low, and shader files all follow. Things pushed after `cast` throw no shadow. See `skin.blood`.

**A new way to move or hold something**: a stance is a `W_` mode in `stances.blood`, a deed is a clip in `moves.blood` plus `g.act_out(DEED_..)` where it happens; others then see it by themselves. Look at it with `tools/x motion moves NAME` (add a line to `TAKES` in `film.blood`), from inside with `tools/x motion hands` at three shapes of screen, over a bad line with `tools/x motion watched`, and `--film x --reel crowd` says what fifty people cost. The tests go from every state to every other and refuse a jump, a bent-back knee or an open sleeve.

In a realm without sky, `den_at` in `frame.blood` says what color its air, fill light, lamps and glow from below are. `Lab.feel` turns the weather overhead into clouds, wet ground and fog.

    tools/x shot out.png --gfx low|medium|high|ultra --frames 32     pictures build up over several frames
    tools/x shot out.png --frames 200 --size 1920,1080               also prints graphics card time per pass
Sounds are lines of text (docs/SOUND.md). Say `g.sound_at("name", at, volume, pitch)` for something that happened; add its line to `core/sound_bank.blood` or a bank of your own. `g.note` is the old way and still works. A new body plan needs a line in `gait_of` in `game/ears.blood`. Recordings (docs/MUSIC.md) replace a sound by its name, so nothing in code changes for them; `core/vorbis.blood` decodes them and trusts no file. After changing how music is made or kept, run `python3 tools/music_test.py`; it needs a build.

Gates and realm edges: a membrane 16320 blocks from each realm's middle turns everyone back (`realm_edge.blood`, `fence`). To move a player far, use `g.arrive(place, yaw, label)`: it covers the client's screen until the land is there and keeps them safe meanwhile. `find_room` and `clear_room` (`portal_site.blood`) give a safe place to put them. `core/ring_plan.blood` works out which ring somebody is building and what it lacks, for the outline (`game/ring_guide.blood`) and the words under the crosshair. docs/GATES.md is for players.

## Daily use

    tools/x check | test | build | live | play | crew | agents | all
    tools/crew_test.py [here] [abroad] [own]                         /make and companions with a fake agent; nothing is spent
    tools/x serverbuild && tools/x server [--only PART]    bloodcraft-server, started, joined, killed and restored
    tools/x shot out.png --creative --run "tp ~ ~30 ~;time 0.2;spawn loper ^ ^ ^" --look YAW,PITCH --size 1280,720 --wait 0.5
    tools/x guard | net | fuzz 0:20    what must not be possible; read docs/SECURITY.md before you add a message or a command
    tools/x bench [--radius N]    frame times, chunk and server costs, memory; compare two builds back to back
    .build/bloodcraft --netbench  32 players and 200 creatures: server step and KB/s for each
    tools/x bench --blind         the same without waiting for the GPU: only the main thread, and steady on a busy machine
    .build/bloodcraft --pieces    generation and meshing alone; compare its instruction counts, the machine is noisy
    .build/bloodcraft --hidden 20 --solo --fresh    a game with no window, for driving with .build/bcraft

    tools/x steady                a server held up for ten seconds on a slow disk: nobody may drop, and it says what took how long

**Never wait on the main loop.** `std.sys.Fs.write` and `write_text` force the file and its folder onto the disk before they return: 15 ms here on a good day, seconds while others write, and everyone on the server stands still for it. Use `put_loose` for what can be made again, `put_soon` for what must last, and `Plug.keep` for worlds (`game/disk.blood`). To see what holds a loop up, run with `BLOODCRAFT_SLOW=250`: every turn over 250 ms is printed with its parts, and with how much was computing, waiting for a core or waiting for something else. A new part of a loop ends with `Plug.lap("name")`. `BLOODCRAFT_STALL=FILE` holds the loop up for as many seconds as FILE says once it appears, and `tools/slow_disk.c` makes a disk slow for one program and names every file its main loop waited for.

Set `BLOODCRAFT_HOME` and `BLOODCRAFT_SOCKET` (keep the path under 100 bytes) to a folder of your own when you run a game by hand, so you don't collide with anyone else's. Never open a visible window from an automated job, and stop any game you start. `bcraft heard` prints the last lines the player saw. LOOK at the pictures you render: a passing check says nothing about looks.

## Blood, as learned the hard way

- `~/.blood/default/share/skill/std.sig` and `pkg.sig` hold every signature. Grep them; don't guess. Sources and docs: [github.com/anomalyco/blood](https://github.com/anomalyco/blood).
- `"""` must be followed by a line break. `$` in strings interpolates; write `$$` for a dollar.
- No `&`; no `mut` in patterns, so you can't mutate through `if x is .Some(mut y)`; index instead.
- Closures can only be passed directly to a call, never stored. In a condition, wrap them: `while f({ x => .. })`.
- `if c { .None } else { .Some(x) }` needs a type on the `let`. Slices to `Vec`: `[v[k] for k in a..b]`.
- `text.find` and friends raise; use `(try s.find("x")).ok()`. `Vec.pop/remove/swap_remove` raise: use `?? fallback`.
- Integer overflow, bad indexing and division by zero trap, and a trap ends the program. Anything reading outside data must return `Option`.
- Casts are `to_i32()` and so on: they wrap for integers and saturate for floats.
- Services (`needs { .. }`) must be threaded through. An `extern service` op may take slices, never raw pointers.
- `Vec` struct fields: `std.mem.take(mut x.field)` to move out, work on it, put it back.
- A `const` table whose rows hold a `str` or `Vec` is copied whole on every read. In hot code keep rows `@derive(Copy)` and put names in a table of their own. Random branches are slow too: pick from a small table instead.
- Heavy tests need `--engine native`, which `tools/x test` uses.
- Files over about 600 lines are better split. Match the existing style: short doc comments that say why.
