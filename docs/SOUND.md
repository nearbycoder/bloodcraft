# Sound and music

Every sound is a line of text that `game/synth.blood` renders to a clip the first time it is needed; from then on it is only played back. Music is written as it plays by `game/music.blood`, on instruments described the same way. Recordings may stand in for any of it: see [MUSIC.md](MUSIC.md). Without the `audio` folder everything still sounds.

## Making a sound happen

On the server: `g.sound_at("NAME", at, volume, pitch)`. For a block, `g.hear_block("break", block, at, 1.0)` picks the sound of its material (`step`, `tap`, `break`, `place`). For a creature, `g.voice(mob, ALERT, 1.0)` (IDLE, ALERT, HURT, DEATH). An unknown name is silent, so nothing needs checking.

From a plugin, the console or `bcraft`: `sound NAME [X Y Z] [VOLUME] [PITCH]`. `sounds` lists the names.

Don't send footsteps, landings, strokes, wingbeats, idle calls, wind, rain, machine hums or interface clicks. Each client works those out from what it sees, in `game/ears.blood`. A machine hums while its unit is `busy`; name a sound `hum_BLOCK` to give one block a hum of its own.

A block's material comes from `defblock ... sound=wood`, or else from its name and paint. Materials: stone wood soil sand glass metal leaves bone snow moss flesh liquid.

A creature named `KIND` uses `KIND_idle`, `KIND_alert`, `KIND_hurt` and `KIND_death` where they exist. Without them it gets a voice made from its name, build and size. Other calls are named too: `g.call_out(m, "lull_call", 1.0)` plays one from its head, pitched to its size. `--play check` lists the kinds still without a voice of their own.

A world event plays `omen_NAME` as its warning and `omen_NAME_peak` when it breaks; without the first it gets `omen_near`. So `defevent` and one `defsound` make an event with a sound of its own. Each boss attack is given away by one of `tell_ground`, `tell_fire`, `tell_charge`, `tell_light` and `tell_above` (`boss_tell` in core/sound_doom.blood).

## Describing a sound

    defsound NAME [vol= jitter= range= bus= loop= takes=] | SOURCE key=value ... | SOURCE ...

    defsound gong vol=0.9 range=70 | metal f=98 d=4 hard=0.3 | noise bp=2500 d=0.03 v=0.3
    defsound chirp takes=4 | sine f=1200>1900 d=0.08 n=3 gap=0.1 wander=0.2

| Before the first bar | |
| --- | --- |
| `vol` | How loud, against other sounds. Loudness is measured and matched, so 1 is a loud thing close by whatever the layers do. |
| `jitter` | How much pitch varies each time, 0 to 0.5. |
| `range` | Blocks away at which it is gone. |
| `bus` | `effects`, `ambience`, `music` or `interface`: which volume setting rules it. |
| `loop` | Seconds before it repeats without a seam. Tremolo rates should fit a whole number of times. |
| `takes` | How many different versions to render, up to 6. |
| `file` | `file=PLUGIN/NAME` plays the recording `plugins/PLUGIN/sounds/NAME.ogg` (or `.wav`). Layers are then optional; if given, they are heard until it has arrived. |

Sources: `sine tri saw square fm noise crackle pluck voice`, and struck bodies `wood stone metal glass bone skin`.

| Key | |
| --- | --- |
| `f` | Hertz. `f=300>200>90` glides through up to four values. |
| `v` `at` | Loudness against the other layers; seconds before it starts. |
| `a` `h` `d` | Attack, hold and decay, in seconds. |
| `lp` `hp` `bp` `q` | Filters, in hertz, and how narrow. They glide too. |
| `vib` `trem` | `vib=5,0.3`: times a second and semitones. `trem=8,0.6`: times a second and depth. |
| `fm` | `fm=1.41,3`: the modulator's ratio and strength. |
| `n` `gap` `fall` `wander` | Repeats: how many, seconds apart, how much loudness each keeps, how far pitch strays. |
| `vow` `form` `breath` `rough` | Voices: vowels `a>o`, throat size (above 1 is small), breath, growl. |
| `rate` `hard` `drive` | Pops a second for `crackle`; how hard the striker is; distortion. |

A sound may have 12 layers and last 14 seconds.

## What happens to it on the way

`game/mixer.blood` places it left or right, later and duller with distance, and muffled for each wall between. `ears.blood` feels out the room with one ray a frame: closed stone places echo, open or leafy ones don't. Under liquid everything is muffled. When the player is suddenly elsewhere, through a gate or on another server, the old place fades and the new one rises over half a second. A limiter keeps the sum from clipping.

## Volumes

`volume` shows them; `volume music 40` or `volume 70` (master) sets them, from 0 to 100. Kept in the file `volume` in the game's folder. In code: `sh.sound.levels()` gives and `sh.sound.set_levels([master, effects, music, ambience, interface])` sets them, 0 to 1; then `save_levels()`. `DIALS` has the names in order.

## Music, for screens and commands

`music` says what plays; `music from recorded|live|both` chooses where it comes from, `music often off|rarely|sometimes|often|always` how short the silences are, `music skip` moves on. A mood with no recording is always written live, and so is a piece whose file doesn't come in 4 seconds.

In code: `sh.sound.now_playing()` is a title, empty in a silence; `piece_now()` adds whether it is live and how far along; `skip()`; `set_music(FROM_RECORDED, 2)`, the second a place in `MUSIC_OFTEN`, then `save_levels()`. `sh.sound.u.source` and `sh.sound.u.often` hold the choice. Set `sh.sound.quiet` each frame to silence everything while the window isn't in front.

## Recordings

`game/takes.blood` is the socket for recorded sound. It opens no files. `game/recs.blood` does that, on the thread in `game/reels.blood`, and calls it from the main thread. [MUSIC.md](MUSIC.md) has the files, the lists and what plugins can bring:

    s.expect("break_wood", 4)                      recordings of this name exist, 4 takes
    if s.next_wanted() is .Some((name, take))      someone heard it without one: decode this take
    fit_recording(samples, loops)                  on a worker thread: mono, 44100 Hz; levels it and trims the ends
    s.record(name, take, fitted)                   from now on it plays instead of the synthesized one
    s.add_tune("day_1", "First light", "day dusk", 184.0, -16.0)    file name, title, moods, seconds, LUFS of the file
    if s.hungry() is .Some(h)                      decode `h.pairs` pairs of `h.name`; a new `h.serial` starts at its beginning
    s.feed(h.serial, left_right, last)             the next stretch, in order
    s.forget_recordings()                          back to synthesized sound; frees the memory

A recording keeps its name's volume, range, pitch and jitter. Loops need a second more than they should last, which is folded over the seam. A sound a plugin defines again keeps the plugin's version. Creature voices are named `KIND_idle`, `_alert`, `_hurt` and `_death`, and any kind can have recordings, even one without a line in the banks.

## Listening and checking

    .build/bloodcraft --wav out.wav --play NAME      every take, or three turns of a loop
    .build/bloodcraft --wav out.wav --play recorded:NAME      the same from audio/effects, and how loud each take is
    .build/bloodcraft --wav folder --play all        each sound in its own file
    .build/bloodcraft --wav out.wav --play music:day    dusk night cave under danger red build boss
    .build/bloodcraft --wav out.wav --play heard:day:40,danger:15,day:60     recordings and all, one moment after another
    .build/bloodcraft --ogg in.ogg --wav out.wav     decodes a recording, and says how long that took
    .build/bloodcraft --play check                   peak, loudness, clicks and seams of every sound
    .build/bloodcraft --hidden 20 --solo --fresh --tape out.wav     what a player would have heard

A hidden game opens no speakers. `--tape` prints how long the sound took to make.
