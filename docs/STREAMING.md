# What a server can give a client

Nobody installs anything to join. A server's plugins run on the server; a player's game receives **what they made as data**: definitions, pictures, sounds, screens and effects. No code ever crosses the line, in either direction, so there is nothing on the client to put in a sandbox. Walk to another server and all of it is gone, because every server starts a player's game from the plain one.

![An untouched game before a gate, and behind it on a server with the plugin Assay](shots/equal-hop.png)

This page is for whoever adds a new kind of thing to that list. The rule: the client must know the ability itself, the server only says *which* and *how much*, and every number has a limit that the client enforces.

## The list

| What | How it comes | What the client enforces |
| --- | --- | --- |
| Blocks, items, creatures, shots, liquids, machines, recipes, goals, weather | One `def...` line each, the same a player could type | Each number is clamped, names are plain words. Room for 32,000 blocks, 8,000 items, 200 creatures, 250 shots, 24,000 recipes, 8,000 machine processes, 600 goals, 64 ore veins, 200 kinds of weather. A full table answers with an error and changes nothing |
| Numbers for blocks and items | `defnames`, first | Names already known keep their place; see [PLUGINS.md](PLUGINS.md) |
| Shapes and models | `boxes=`, `defmodel` | Boxes only. 24 parts, 96 boxes, 8 deep in a model; 500 models and 12,000 boxes in all; within a block's width of the block |
| Bodies of creatures | `defbody` | 48 parts, 300 bodies; each box within ten blocks; it moves in one of eleven ways the game knows |
| Movement of a model's parts | Turn, swing or slide, with a speed and a reach | Worked out by the client; nothing is sent while it moves |
| Abilities of a body | `gifts=`, or lent for a time | Nine that the client knows, each with a most; `rule gifts off` ends them |
| Outlines before a click | `aim=` | Seven shapes, at most 512 blocks, only in loaded land |
| Pictures | PNG, by hash | 1 MB and 512 by 512, read from the header before it is decoded; 1,024 files and 48 MB a server |
| Sounds | `defsound`, a line that says how to make it | 12 layers, 14 seconds; the client makes it off the main thread |
| Recordings and songs | Ogg Vorbis or WAV, by hash; `defsound file=`, `defmusic` | 1 MB each, 3 MB for a song and 24 MB of songs a server; decoded off the main thread by the game's own reader (`core/vorbis.blood`), which has bounds on every table |
| Screens and panels | Lines of a small page language | 60,000 bytes and 1,200 lines a page, one screen and 40 panels. The game writes above each which plugin it is from |
| Keys and commands | A name, the usual key, what it does | 500. The player can move every key, and the game's own win |
| Facts and gauges on items | A label and a line, a bar from 0 to 1 | 80 letters, six lines an item |
| Effects | A beam, ring, sigil and so on with a place, color and life | 400 at once; 400 kinds of particle and 2,000 in one puff |
| Map marks, words on the HUD, signs | Text and a place | Counts and lengths, no formatting |

Anything outside this makes the client end the connection and say so. It never stops the game.

## How each thing is checked

- **Grammar.** `core/wire.blood` reads every frame through a reader that answers `.None` when bytes run out or a number means nothing. A frame that is half right counts as wrong.
- **Pictures and sounds** are named by the SHA-256 of their bytes. The client asks for what it lacks, checks what arrives against the name, and keeps it on disk under that name alone, never under one the server chose. The disk cache has a limit and forgets the oldest.
- **Definitions** go through the same code as a command, but only words that begin with `def`. There is no definition that writes a file, opens a link, runs a program, moves a player or reads a key.
- **What is made of them** is checked again where it is used: a cell that names an unknown block ends the connection; an unknown item in a slot does too.

Tests that lie on purpose: `core/hostile_tests.blood` (nonsense in good frames, real frames with flipped bits), `core/streaming_tests.blood` (hundreds of nonsense definitions, then a land built from them, walked on and drawn), `core/assets_tests.blood`.

## Why it feels instant

The client runs the same rules as the server, on the same definitions. Digging, placing, flying with a charm, the outline of a wide pick and the satchel are worked out at once and settled when the server answers. What a plugin decides in its own code takes one trip to the server: a click on a table, a spell, a refusal. So put into a definition whatever has to be instant, and lend a gift for a few seconds instead of steering a body.

Joining is quick for the same reason: definitions are text and travel packed, land comes nearest first, and pictures come last. A server with Assay and Foundry, over a line of 20 Mbit/s and 40 ms (`tools/assay_join.py`): walking 0.8 s after connecting, 67 KB in; all 64 pictures after 5.8 s, 151 KB in. The second time the pictures come from the player's disk.

## What a server can't do

- **Send code or shaders.** One bad program would be every player's problem, and a shader can hang a graphics card.
- **Draw freely on the screen, or every frame.** Screens are pages, and a bar moves when its number does. We built a large plugin (`plugins/assay`) and it needed no more. If something does, the next step would be a formula on a page's number, such as `bar={clamp(t / 3)}`: one expression, no loops, no memory, at most 64 operations, a fixed number of them a frame. It isn't built.
- **Read anything of the player's.** Their files, keys held, other servers, skin files and clipboard are never asked for. A page returns only the fields it showed.
- **Leave something behind.** Except pictures and sounds in the cache, by hash, which are used again only when a server names the same hash.
- **Pass for the game itself.** The game names the plugin above its page, and a page can't do what the real menus do. It can still ask for something in words, so nobody should type a password into one.

## When the plugin goes away

What it brought stays in the world as clear stand-ins which keep their place, state and contents, and wake when it returns. See "When a plugin goes away" in [PLUGINS.md](PLUGINS.md).

## Adding a kind

1. Say it as a `def` line or a frame of numbers, never as something to run.
2. Put a limit on its size, its count and its cost for each frame, and enforce it where the client reads it.
3. If a player feels it, let the client work it out from the definition.
4. Add the word to `core/streaming_tests.blood`, or the frame to `core/hostile_tests.blood`.
5. Add a row above.
