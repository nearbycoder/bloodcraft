# The scripted player

`bloodcraft --script FILE` starts a game with no window and plays it through the same keys, mouse and typed text that a person uses. It exits with 1 if any step fails.

    tools/x play tests/play/first.play     or tools/play.py FILE, which also takes game options
    python3 tests/play/ladder.py [SEED]    empty hands to a hemite pick, timing each rung
    python3 tests/play/newcomer.py         somebody new, in the menus only: a first world, then one with a friend
    python3 tests/play/keeps.py            leaves a world and quits, and checks that everything is still there
    tools/download_test.sh FILE.tar.gz     unpacks a package as a stranger would and plays it
    tools/play.py survival                 a longer play that looks at the world and decides what to do

Pictures land in `.build/play/NAME/shots/`. Look at them: a script only notices what it was told to check. To judge movement, `film NAME 12` takes twelve pictures a sixtieth of a second apart in the game, however long each takes to save.

One step a line, `#` for comments. A first line like `# options: --creative` adds game options, and `# env: BLOODCRAFT_ES=2` sets a variable. The list of steps is at the top of [script.blood](../game/script.blood). The ones worth knowing:

- `on TEXT` puts the pointer on words the screen is showing, and `click` presses there, so a script keeps working when a layout moves.
- `expect clear` fails when two pieces of text overlap. Use it after opening anything.
- `expect COMMAND = TEXT` asks the game; `until SECS COMMAND = TEXT` waits for it.
- `poke TEXT` taps with a finger instead, `reach X Y Z` a block (`reach X Y Z top` its upper side), `stroll X Z` walks there on the stick; more such steps are at the top of [script_touch.blood](../game/script_touch.blood). Give the game a screen for it: `--touch 2.75`.
- `run COMMAND` skips the player's hands. Use it only to set a scene.

## By controller

`plug xbox` (or `playstation`, `nintendo`) puts a made-up controller into the game that plays, and nowhere else on the computer. After `with pad`, `walk`, `aim` and `dig` push its sticks and pull its trigger, `on TEXT` steps to the words with the pad alone and fails if there is no way there, and `type TEXT` writes on the keyboard on the screen. `button a`, `button rt 0.8`, `stick right 1 0 0.3` and `unplug` do what they say, and `expect rumble` holds when it has shaken since the last time that was asked. The steps are listed at the top of [script_pad.blood](../game/script_pad.blood).

`HANDS=pad tests/play/menus.py solo friends` goes through the menus the same way: whatever a mouse reaches there has to be reached by controller too.

## Adding one

A play has no window, and what the game does only with one is not in it. `# options: --shown` plays it the way players have it, with a window on a screen that isn't there: see `window.play`.

When you add a screen, a key or a thing to do, add a short `.play` file for it in `tests/play/`. For plays that must react, `tools/play.py` is also a Python module: `Game("name")` starts a game with `--script -`, `do("walk 10 4; dig 10 32 5")` plays steps and waits, `scan()` and `near()` look at the blocks around.

A line `# pack NAME block/grass_block_top 90 180 60` puts a picture of that color in a tiny texture pack for the play to wear.

A world keeps the mode it was made with, so a play that needs creative starts with the line `# options: --creative`.

A play that needs plugins names them on a line starting `# plugins:`, and waits for one with something only that plugin makes, `until 60 give red_notes 1 = ok`, since building takes a moment.

## Films

`tools/film.py SCENE.play` plays a scene and films it at a perfect 60 pictures a second, however slow the machine: with `steady on` the game takes a sixtieth of a second for every picture and waits until each is done and the land in sight is there. Scenes live in `tools/films/`, films land in `.build/films/`.

    tools/film.py tools/films/opening.play --draft        small, plain and quick, to judge the picture by
    tools/film.py tools/films/opening.play                1920x1080; `--size 1080,1920 --tag tall` for an upright one
    tools/film.py --sheet FILM.mp4                        twelve moments side by side
    tools/film.py --deliver FILM.mp4 FOLDER NAME          mp4, webm and stills for a web page, each to a size in MB

What a scene can do beside the steps above:

- `friend Moss 113 48 61 patchling` brings somebody into the world, in a skin from `skins/`. They are real players with keys of their own: `Moss: go run 100 60 92 61`, `Moss: look 117 47 58`, `Moss: run emote wave`, `Moss: hold w`. Their steps run beside yours. Give places in full, not with `~`.
- `camera with Moss` and then marks, `camera SECS X Y Z to X Y Z LENS`, let the camera travel along a smooth way, counted from whoever it goes with. `camera go` starts it. The rest is at the top of [crane.blood](../game/crane.blood).
- `reel NAME SECS` films, `reel done` waits for the end of it.
- `also SECS COMMAND` gives a command that much later while other steps go on. `keep NAME COMMAND` keeps what a command answered, to say again as `$NAME`: `keep hill spawn barrow 99 47 61 ids=yes`, `run mob $hill go 74 44 67`.
- `write TEXT` types a letter at a time. `hush` empties the chat. `go run X Z ...` and `look X Y Z` move like a person.
- `wide: STEP` and `tall: STEP` are steps for a lying or an upright picture only.
- `until 90 at = X Z` waits until the player is within a step or two of a place. In somebody else's world nothing else can be asked; `see` and `beyond` work there too.
- `prefer fov 96` widens the player's own view, for an upright picture through their eyes, and `prefer scale 1.5` makes the interface large enough to be read on a phone. The camera has a lens of its own, and shows nothing of what its player feels.
- `# partners: ONE.play TWO.play` starts more games beside this one, as servers at `127.0.0.1:$PORT1` and `:$PORT2`. Each says `run waypoint add ready` when its world stands. The one that films says `tempo tell` and the others `tempo hear`, and all live by one clock.
- `# plugins: foundry arcana` lends the world plugins that come with the game. `# files: MINE=plugins/its.blood` puts a file from beside the scene into the game's folder, and `save FILE NAME` puts one there in another's place while it runs, as an editor would.
- `# companion: SHELL LINE` answers `@ivo ...` in place of an agent.
