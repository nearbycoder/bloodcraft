# Music

The game plays two kinds of music. **Recorded** pieces were made beforehand and come in the `audio` folder. **Live** music is written as it plays, from the world's own seed, so no two worlds share it. You hear recorded pieces where there are some for the moment, live music where there are none, and long silences in between.

    music                                  what is playing
    music from live|recorded|both          which kind you want; `both` mixes them
    music often off|rarely|sometimes|often|always     how long the silences are
    music skip                             on to something else
    volume music 40                        how loud

Type these after `/`, or send them with `bcraft`. They change only what you hear, and are remembered. Settings has the same under Sound, and a button there, "Make your own", for what comes next.

A fight fades its own music in over the tune that was playing. If it is over within a minute and a half, the tune goes on from where it was.

## Making your own

Describe a piece, and an open music model on your own computer makes it while you play on:

    music slow harp and rain on a tin roof
    music mood=cave seconds=120 loop=yes deep drones and dripping water
    music keep The tin roof      music drop      music again      music stop

When it is done it plays. `music keep` puts it in the `music` folder and plays it at that moment from then on; without `mood=` it suits any quiet one. Moments: `day dusk night cave under danger red build boss title storm ice far train any`. Expect some minutes on a fast graphics chip, and far longer without one.

Sounds work the same way. Listen to one, then say which of the game's sounds it should replace:

    sound heavy wooden door closing in a stone hall
    sound keep door_close        sound drop       sound forget door_close

Only you hear what you keep. Nothing you type or make leaves your computer.

### Setting it up

No model comes with the game. The ready script uses ACE-Step 1.5 for music (MIT) and MOSS-SoundEffect 2 for sounds (Apache-2.0):

    python3 tools/makers/make-audio.py --check      says what is here, where, and what is missing
    python3 tools/makers/make-audio.py --setup      looks for them, says what it would download, asks, then does it: up to 50 GB

Then put one line in a file named `maker` in the game's folder:

    python3 /full/path/to/tools/makers/make-audio.py

**Are the models on this computer already?** Then they can stay where they are. Both commands look through the Hugging Face cache and ComfyUI. For any other folder, put its path in a file named `models` in the game's folder, one to a line, or in front of the command:

    BLOODCRAFT_MODELS=/path/to/models python3 /full/path/to/tools/makers/make-audio.py

Such folders are only read. What a song needs to change it copies into the game's folder first, and where `bwrap` is installed the folders can't be written to at all. ACE-Step is found as it comes from its makers: `checkpoints/acestep-v15-turbo` with `vae` and `Qwen3-Embedding-0.6B` beside it. The single file packed for ComfyUI is a different format and isn't used. The programs themselves are looked for in `ace` and `moss`, their Python in `va` and `vm`.

The game runs one job at a time, at the lowest priority, and only when 12 GB of memory is free (`BLOODCRAFT_MAKER_MB` changes that). It uses the processor, up to six threads of it, and not the graphics chip. On a fast one that was busy with other things, a song of half a minute took two minutes and a sound twelve: the sound model always makes ten seconds and throws the rest away.

**The graphics chip is off, and is best left off.** `BLOODCRAFT_MUSIC_ON_CHIP=yes` in front of the command lets songs use it, which is many times faster, **but it can freeze the picture**: while the game was drawing on the same chip, a song has hung it, and the restart that followed closed other programs too. Save your work first. Sounds never use the chip.

### Another model

`maker` may hold any command. It is run with the path of a small file as its last argument:

    {"kind":"music","prompt":"slow harp","seconds":90,"mood":"night","loops":false,"seed":7,"out":"/path/new.ogg"}

`kind` is `music` or `sound`. Write an Ogg Vorbis file to `out` and finish with exit code 0. A sound may also be a WAV. If it fails, the last line it printed is shown to the player. What the player typed is only ever inside that file, never on a command line; keep it so.

## Your own files

Put Ogg Vorbis files in `music/`, with a line for each in `music/music.list`:

    # FILE | TITLE | moments | options
    rain.ogg | Rain on tin | night storm | loop gain=0.8

Names are lowercase letters, digits, `_`, `-` and `.`. A file in `music/effects/` with the name of a sound and no ending, such as `music/effects/door_close`, replaces that sound.

## For everyone on a server

What players make stays theirs. Music for everyone comes from a plugin or from whoever runs the server: put songs in `plugins/NAME/music/` and say `defmusic NAME/tide for=night title=The_tide loop=yes`. It takes the same rights as any other definition. Songs may be 3 MB each, about four minutes, and 24 MB together; sounds 1 MB each. Players fetch them once, while they play.

A server itself needs no `audio` folder.

## How it works

`core/vorbis.blood` is a Vorbis decoder written in Blood. It trusts nothing in a file: every count and index is checked, sizes are capped, and a damaged file simply ends. `game/reels.blood` is a thread that reads and decodes about a second at a time, so a song is never in memory whole and the picture never waits for a disk. `game/recs.blood` knows which files there are, `game/takes.blood` and `game/music.blood` decide what plays when, and `game/maker.blood` runs the command above.

How the game's own recordings were made is in [AUDIO_CREDITS.md](AUDIO_CREDITS.md).
