# The scripted player

`bloodcraft --script FILE` starts a game with no window and plays it through the same keys, mouse and typed text that a person uses. It exits with 1 if any step fails.

    tools/x play tests/play/first.play     or tools/play.py FILE, which also takes game options
    python3 tests/play/ladder.py [SEED]    empty hands to a hemite pick, timing each rung
    python3 tests/play/underworld.py       makes a gate by hand, walks to the underworld and home again
    python3 tests/play/newcomer.py         somebody new, in the menus only: a first world, then one with a friend
    python3 tests/play/keeps.py            leaves a world and quits, and checks that everything is still there
    tools/download_test.sh FILE.tar.gz     unpacks a package as a stranger would and plays it
    tools/play.py survival                 a longer play that looks at the world and decides what to do

Pictures land in `.build/play/NAME/shots/`. Look at them: a script only notices what it was told to check. To judge movement, `film NAME 12` takes twelve pictures a sixtieth of a second apart in the game, however long each takes to save.

One step a line, `#` for comments. A first line like `# options: --creative` adds game options. The list of steps is at the top of [script.blood](../game/script.blood). The ones worth knowing:

- `on TEXT` puts the pointer on words the screen is showing, and `click` presses there, so a script keeps working when a layout moves.
- `expect clear` fails when two pieces of text overlap. Use it after opening anything.
- `expect COMMAND = TEXT` asks the game; `until SECS COMMAND = TEXT` waits for it.
- `poke TEXT` taps with a finger instead, `reach X Y Z` a block, `stroll X Z` walks there on the stick; more such steps are at the top of [script_touch.blood](../game/script_touch.blood). Give the game a screen for it: `--touch 2.75`.
- `run COMMAND` skips the player's hands. Use it only to set a scene.

## By controller

`plug xbox` (or `playstation`, `nintendo`) puts a made-up controller into the game that plays, and nowhere else on the computer. After `with pad`, `walk`, `aim` and `dig` push its sticks and pull its trigger, `on TEXT` steps to the words with the pad alone and fails if there is no way there, and `type TEXT` writes on the keyboard on the screen. `button a`, `button rt 0.8`, `stick right 1 0 0.3` and `unplug` do what they say, and `expect rumble` holds when it has shaken since the last time that was asked. The steps are listed at the top of [script_pad.blood](../game/script_pad.blood).

`HANDS=pad tests/play/menus.py solo friends` goes through the menus the same way: whatever a mouse reaches there has to be reached by controller too.

## Adding one

When you add a screen, a key or a thing to do, add a short `.play` file for it in `tests/play/`. For plays that must react, `tools/play.py` is also a Python module: `Game("name")` starts a game with `--script -`, `do("walk 10 4; dig 10 32 5")` plays steps and waits, `scan()` and `near()` look at the blocks around.

A line `# pack NAME block/grass_block_top 90 180 60` puts a picture of that color in a tiny texture pack for the play to wear.

A world keeps the mode it was made with, so a play that needs creative starts with the line `# options: --creative`.

A play that needs plugins names them on a line starting `# plugins:`, and waits for one with something only that plugin makes, `until 60 give red_notes 1 = ok`, since building takes a moment.
