# The interface

One material, two themes. Panes of thick glass with ichor in them stand before a blurred world, dark or milky.
The same places, shapes and sizes in both: light is the same room with the lamp on.

`.build/bloodcraft --shot OUT.png --kit 1` (controls) and `--kit 2` (things) show every part in every state, `--kit 3` some do and don't, `--kit 4` the buttons of controllers;
add `--light` for the other theme, and `--frames 90` to hear what it costs. Look there before making anything.

| Dark | Light |
| --- | --- |
| ![Controls, dark](shots/kit-1-dark.png) | ![Controls, light](shots/kit-1-light.png) |
| ![Things, dark](shots/kit-2-dark.png) | ![Things, light](shots/kit-2-light.png) |

## Rules

1. **Never write a color in a page.** Take it from `u.look` by what it means. Then both themes work, in plugins' pages too.
2. **What a player owns sits in a drop of dark ichor**, in both themes (`u.slot`, `u.well(.., true)`); words on it are `on`.
   **An empty place is a dent** (`false`). So a page shows at a glance what is there.
3. **One main action to a screen** (`.Ember`, `big` if there is room). Everything else is plain or quiet. `.Danger` is only for what can't
   be undone, and asks first.
4. **Never by color alone.** Chosen has a ring or a bar, a switch has a tick and a side, trouble has a sign and words.
5. **Hover and keyboard focus differ.** Hover brightens. Focus is a double ring that stands off. `u.sense` and `u.focus_mark` do both.
6. **No words on the bare world.** Give them glass, or `shadow_text` for a name over somebody's head.
7. **Panes fit what is in them.** Measure first (`text_width`, `wrap`, `para`), then draw the pane. No half-empty boxes.
8. **Say what happens next**, in plain words and sentence case: "Delete Red Hollow?", not "Confirm". No dashes, no jargon.
9. **Every page works from a sofa, by controller alone.** What can be pressed can be reached by going to it, what is pointed at is never
   the only way to see something, and keys are named by `u.keycap`, `u.hints` or, inside a sentence, `u.told_as`, so they turn into the
   buttons of whatever is in the player's hands. [INPUT.md](INPUT.md) says how little a page has to do for that.
10. **Nothing yet** is a page too: `u.nothing` says what would be here and how to get it. **Waiting** says for what, and how long so far.

![Do on the left of each pair, don't on the right](shots/kit-3-dark.png)

## Colors, by meaning

| Name | For |
| --- | --- |
| `words`, `faint`, `accent` | To read; only helps; should be noticed |
| `good`, `lack` | Enough; not enough or wrong |
| `line`, `wash` | Outlines and dividers; the breath under the pointer |
| `pane` | The glass itself |
| `well`, `drop`, `on`, `on_faint` | A full place; the chosen one; words on them |
| `ring` | Around what is chosen, and the caret |
| `act`, `harm` | The main action; one that can't be undone |

`ui.wear(light)` dresses what is drawn after it, from 0 (dark) to 1 (light). The glass keeps what is behind it within a narrow band of
brightness, so every word color keeps at least 4.5 to 1 over snow, night or flowers; `game/glass_tests.blood` checks the numbers.
`ui.drift(want, held, dt)` follows the day into the other theme over six seconds, and waits while a page is open.
`ui.solid` turns the blur off, for "reduced transparency" and slow machines; the contrast is the same.

The old names (`BONE`, `ASH`, `EMBER`, ...) still work and turn into these in the light theme. Don't use them in new pages.

## Sizes

A unit is a pixel at 1280x720; multiply by `u.s`. Sizes of text are the height of a capital.

| | Units |
| --- | --- |
| Name of a screen, of a thing | 21, 15 (`heading`) |
| Words to read, words that help | 9.5 to 10, 8.6; never below 8 |
| Button, field, row | 34, 34, 46; a main button 46 |
| Slot, and the step to the next | 52, 57 |
| Inside a pane, between groups, between things | 28, 24, 8 |
| Corners: pane, big button, control, slot | 16, 14, 11, 11 |

## Fingers

Rows of controls stand `u.line(34.0)` apart: the number itself for a mouse, and never less than a fingertip on a phone or tablet. `u.phone` says whether this is one, and decides how a page is laid out; `u.touched` says whether fingers were used last, and decides words only. `u.thumbs` says whether the walking stick and its buttons are over the world, for what has to keep clear of them while playing; with a controller connected they never are.
The kit's controls feel fingers by themselves. A page that tests the pointer itself says what can be hit with `u.catch`; see [TOUCH.md](TOUCH.md).

## Movement

`d.glide(id, from, to, secs)` moves a value and can turn back at any moment; `d.enter(id)` runs from 0 to 1 when something appears.
Hover takes 0.10 s, a switch or a sliding choice 0.14 to 0.16, a dialog 0.16. Nothing is slower than 0.2. What is drawn is what is hit.
With `d.calm` (reduced motion) everything is where it is going at once.

## Sound

A control says what was done to it (`d.cue(.Press)`, `.Main`, `.Turn`, `.Slide`, `.Open`, `.Close`, `.No`), and `game/touches.blood` plays it, once.
The kit's own controls all do; one of your own calls `d.cue` when it is hit. Opening and closing a screen sounds by itself.
Pressing something that is off answers with `.No`, so nothing is ever silently dead. The sounds are `ui_...` in `core/sound_bank.blood`.

## Where things are

| | |
| --- | --- |
| `game/glass.blood` | Colors and shapes: `pane`, `well`, `drop_of`, `lit`, `chosen`, `etch`, `rule`, `wash`, `heading`, `strong`, `para` |
| `game/widgets.blood` | `button`, `row`, `toggle`, `tick`, `slider`, `choice`, `tabs`, `field`, `secret`, `scroll`, `tooltip`, `confirm`, `prompt` |
| `game/parts.blood` | `press` (icons, busy, not now), `slot`, `count`, `tube`, `keycap`, `hints`, `search`, `menu` with `hang`, `nothing`, `notice`, `spin` |
| `game/aside.blood` | A word that belongs to no page (the phone is hot): `Aside.show` finds it a place clear of controls and words, or waits |
| `game/glyphs.blood` | The buttons of a controller, in three styles: `glyph`, `in_hand`, `pad_foot` |
| `game/letters.blood` | The keyboard on the screen |
| `game/telling.blood` | `told_as`: sentences that name a key, for whoever reads them |
| `game/signs.blood` | The icons, by name; how to add one is in [TYPE.md](TYPE.md) |
| `game/veil.blood` | The one blurred copy of the picture that all glass shares |
| `game/ui_shader.blood` | How each of them is drawn |

A list inside `scroll` fades at an end when more lies beyond it, so no line is ever cut in half; a page does nothing for it.
Anything else kept in a box with `clip` can ask for the same with `soften(top, foot)` right after it.

A page that uses `u.menu` ends with `u.hang(mut d)`, so the open menu lies over everything.
