# Changing a running game from outside

`bcraft` talks to the game you are playing, from a terminal, a script or an AI agent. Nothing needs restarting. Every block marked `sh` below that touches the world is run by `tools/cli_test.py`, so it works as printed.

A game listens on a socket only your user can open. `BLOODCRAFT_SOCKET` names another one, to run two games; `BLOODCRAFT_HOME` is the folder with `plugins/` and `worlds/`.

## Starting

    bcraft play                     the game, in the world called home
    bcraft play cavern              another world
    bcraft server cavern            the same with no window, for others to join
    bcraft join 192.168.1.20        someone else's world

Words after these go to the game unchanged.

## Commands

Anything the console takes, without the slash. `~` counts from the player's feet, `^` from the block they look at.

```sh try
bcraft pos
bcraft set 10 100 10 bonebrick
bcraft get 10 100 10
bcraft spawn clot 12 100 12 3
bcraft say The tools are here
```

`bcraft help` lists every command and `bcraft help fill` explains one, with or without a game. A typing slip gets the nearest name: `no block named bonebrik; did you mean bonebrick?`

Several at once, from a file or a pipe:

```sh try
printf 'fill 20 100 20 24 100 24 loam\nset 22 101 22 glowcap\n' | bcraft -
```

`bcraft repl` keeps asking for the next one. `bcraft completions bash|zsh|fish` prints what your shell needs to complete commands, blocks and creatures with Tab; `bcraft completions` alone says where to put it.

## Answers a program can read

`--json` before or after any command gives one line of JSON per command: `ok`, and `reply` or `result`. The exit code is 1 if anything failed.

```sh try
bcraft --json query player
bcraft --json query world
bcraft --json query creatures 40
bcraft --json query machines
bcraft --json query registry blocks
bcraft --json query region 20 100 20 24 101 24
```

`region` answers with a palette and runs of `[index, count]`, x fastest, then z, then y.

## Watching

    bcraft watch                    everything that happens, one line each
    bcraft watch --json chat kill   only these events, as JSON
    bcraft watch break | while read -r _ block x y z who; do bcraft say "$who broke $block"; done

The events are those plugins get; see [PLUGINS.md](PLUGINS.md). `say` is added: what the game tells everyone. A watcher that stops reading is dropped, so it can't slow the game.

## Building

```sh try
bcraft build house 40 100 40 w=9 d=7 wall=ribplank roof=bonebrick facing=south
bcraft build tower 60 100 40 r=4 h=14
bcraft build bridge 40 110 60 70 112 60
bcraft build dome 90 100 40 r=7 wall=clearglass
bcraft build tree 90 100 60 h=9
bcraft text 40 104 80 block=emberlamp facing=south HELLO
```

Also `castle`, `wall` and `pyramid`. The same lines work in the game's console and in plugins.

## Scripts

A script is commands with variables, loops and arithmetic. `{..}` is worked out first; angles are in degrees.

```sh try
cat > stair.script <<'END'
# A spiral stair: bcraft script stair.script x=.. z=.. turns=..
define step a y
  set {x + 4 * cos(a)} {y} {z + 4 * sin(a)} bonebrick
  set {x + 3 * cos(a)} {y} {z + 3 * sin(a)} bonebrick
end
for i = 0 to turns * 24
  call step i * 15, 100 + i / 3
  if i % 12 == 0
    set {x} {100 + i / 3} {z} emberlamp
  end
end
print a stair of {turns} turns
END
bcraft script stair.script x=120 z=40 turns=2 dry=yes
bcraft script stair.script x=120 z=40 turns=2
```

| Line | What it does |
| --- | --- |
| `let n = 3 * r` | Sets a variable. `NAME=NUMBER` on the command line sets it beforehand. |
| `for i = 0 to 10 step 2` … `end` | Both ends are included. `step` may be left out. |
| `repeat 5` … `end`, `while n < 5` … `end` | |
| `if a > 1 and not b == 2` … `else` … `end` | |
| `define post x h` … `end`, `call post 5, 3` | A routine. |
| `print text {n}`, `wait 0.5`, `seed 7` | `seed` changes what `random` draws. |

`sin cos tan atan2 sqrt abs floor ceil round min max random(1, 6)`. A script stops at the first command that fails and says which line it was.

## Schematics and pictures

Files are opened by `bcraft`, on your side. A server never opens a file because a client asked.

```sh try
bcraft export house.schem 40 100 40 48 110 46
bcraft import house.schem 40 100 100 turn=90
bcraft export for-others.schem 40 100 40 48 110 46 names=minecraft
bcraft image sunset.png 140 100 40 w=32 facing=south dither=yes
```

`.schem` is the Sponge format, versions 1 to 3. Foreign block names become the closest of ours; what has no match becomes plain stone and is listed. `map=FILE`, with lines like `minecraft:stone = obsidian`, decides for yourself. `air=yes` also clears the empty parts. Pictures are PNG or JPEG; `facing=up` lays one on the ground.

## Plugins

```sh try
bcraft new glimmer creature
bcraft plugins
bcraft plugin remove glimmer
```

The kinds are `block`, `creature`, `machine`, `spell` and `minigame`. `bcraft plugin install PATH` adds a file or folder someone gave you and says whether it compiled; `--force` replaces the one you have.

To work on a plugin that lies anywhere, in any editor, leave this running. It sends the plugin at every save and prints the compiler's errors or `running`:

    bcraft plugin watch ~/code/ember

`push` does it once and `pull` fetches a plugin with all its files:

```sh try
printf 'namespace ember\npub fn on_event(e: sdk.Event) needs { sdk.Game } { if e.is("load") { sdk.run("defblock ember_block glow=9") } }\n' > ember.blood
bcraft plugin push ember.blood --note "first try"
bcraft plugin pull ember copy
bcraft plugin log ember
bcraft plugin disable ember
bcraft plugin enable ember
bcraft plugin remove ember
```

The world remembers the last ten versions of each; `rollback` runs an earlier one. If someone else changed a plugin since you pulled or pushed it, your push is refused and names them, so nobody's work is lost.

## On someone else's server

Join it with the game as usual. `bcraft` and `bcraft mcp` still talk to the game on your computer, which passes the commands to the server and brings the answers back. The server decides by your role there: an operator may change the world, an admin plugins too. A refusal says which role it takes. Whoever runs the server gives it with `role NAME admin`.

After every change you read where it happened: `ember is running, version 3, in cavern on play.example.org:25077, as its admin`. `bcraft place` tells you beforehand. Pictures are taken on your own screen, and files are read and written on your own computer.

## Worlds

```sh try
bcraft world backup
bcraft world list
```

A backup is saved first by the running game, then copied to `worlds/backups/`.

## AI agents

`bcraft mcp` serves the Model Context Protocol, both the 2026-07-28 revision and the ones that begin with `initialize`. To give it to Claude Code, from the game's folder:

    claude mcp add bloodcraft -- "$PWD/.build/bcraft" mcp

Add `--scope user` before the name to have it in every project. For other clients:

    { "mcpServers": { "bloodcraft": { "command": "/path/to/bcraft", "args": ["mcp"] } } }

| Tools | |
| --- | --- |
| `look_around` `query` `screenshot` | See the world: words, exact JSON, a picture. |
| `run` `script` | Any command, or many with loops. |
| `build` `write_text` `draw_picture` `import_schematic` `export_schematic` | Build. Files come from the game's `exchange/` folder and nowhere else. |
| `change_box` | Move, copy, turn or replace what stands in a box, with what it holds and how it stands. For a companion. |
| `find_flat` `read_region` `place_layout` `blueprint` | Build from drawn layers: find ground, read what stands, place many blocks at once, keep a design. |
| `wait_built` `cancel` `undo` | A companion's blocks are laid at its own pace: wait for them, drop what is left, take back the last request. |
| `crew` `deliver` `remember` | Who else is working, hand over a made thing, write a line into the world's notes. |
| `plugin_guide` `list_plugins` `read_plugin` `write_plugin` `remove_plugin` | Make things that last, in your world or, as an admin, on the server you are playing on. |

Resources hold the guides, the commands and every block, item, creature, recipe and machine. The prompts `build`, `creature`, `plugin` and `fix_plugin` appear as commands in clients that show them. With `--as NAME` everything is done as that companion or player.

To ask an agent from inside the game instead (`/make`, `@ivo`), and to use one that is not Claude, see docs/AGENTS.md and docs/COMPANIONS.md.

An agent with these tools can change anything in your world. Try it on a copy: `bcraft world backup`.
