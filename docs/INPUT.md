# Keys, controllers and touch

The game never asks which button is down. It asks for a deed by name, and `game/input.blood` answers for whatever is in the player's hands: keyboard and mouse, a controller, or a touchscreen.

## Asking

| Ask | Answer |
| --- | --- |
| `sh.set.hit(hits, "jump")` | it began this frame |
| `sh.set.held(keys, "strike")` | it goes on now |
| `sh.set.amount(keys, "use")` | how far, 0 to 1: a trigger half pulled is 0.5, a key is 1 |
| `sh.set.walk(keys)` | (to the right, ahead), each from -1 to 1 |
| `sh.set.gaze(keys)` | (yaw, pitch) in radians a stick or a finger turned the view by; the mouse stays in `m` |
| `sh.set.deeds.device` | `.Keys`, `.Pad` or `.Touch`: the one used last |
| `sh.set.deeds.sticks` | a controller with two sticks is connected, so fingers have no buttons on the screen |
| `sh.set.cap("jump")` | what to press for it on that device, for `u.keycap`, `u.hints` and `u.hint`; empty when there is no such button |

A deed is a row of `BINDS` in `game/prefs.blood`, which has a key a player can change, or a name in `DEEDS` in `game/input.blood`. A new row in either is a new deed; nothing else needs to know.

Each deed has a place of its own in the `keys` and `hits` a frame hands to every page, above the real keys (from 400 on). So a page that already reads `hits` hears every device, and whoever takes a frame's keys away, such as a dialog, takes all of it away. After acting on a deed that must do nothing else, call `sh.set.spend(mut hits, "travel")`.

| Deeds | What for |
| --- | --- |
| rows of `BINDS` | playing |
| `walk`, `turn`, `strike`, `use`, `next`, `prev`, `pick`, `pause` | playing; `strike` and `use` are the mouse buttons, `next` and `prev` the wheel |
| `confirm`, `close`, `to_up`, `to_down`, `to_left`, `to_right` | pages; they also count as enter, escape and the arrows, so a page made of the kit's controls needs nothing more |
| `tab_next`, `tab_prev`, `across`, `sort`, `tell`, `wipe`, `option`, `more` | pages; in a page that has a `Desk`, ask `fresh_deed(d.hits, "sort")` |

`to_...` and `tab_...` go on by themselves while held, and then `hits` holds 2, as a repeating key does.

## Telling

A device speaks between `Win.pump` and `deal`, every frame, through `sh.set.deeds`:

| Say | When |
| --- | --- |
| `used(.Touch)` | the player did something with it, so hints change over |
| `push("jump", 1.0)` | it is held this frame, this far |
| `tap("jump")` | pressed and let go already, so it counts once and no press is lost |
| `stroll(side, fwd)` | walking, each from -1 to 1: pushed halfway, one walks at half speed, on the server and for everyone watching too |
| `turn(yaw, pitch)` | looking, in radians, with the player's own sensitivity already in it |
| `point(x, y)` | where its pointer is, in pixels. `push("strike", 1.0)` then presses there. The mouse is never moved |
| `scroll(1.0)` | the wheel, up above zero |
| `write("a")` | typed text |

`next` forgets the frame before, `hear` listens to keyboard and mouse, then the controller (`game/pad.blood`) and any other device speak, and `deal` puts it all into `keys`, `hits`, `m` and the typed text. Everything after that, in `run` in `game/main.blood`, only reads. What a button means depends on where the player is: `Hands` in `game/pad.blood` is `.Playing`, `.Choosing` in menus, `.Pointing` where things are moved by hand, `.Roaming` on the map, or `.Writing` on the keyboard on the screen. `hands_at` in `game/main.blood` decides.

## Pages by controller

A page made of the kit's controls works by controller without another line: the focus always shows, it steps to what one sees in that direction, a slider takes left and right, `Ui.tabs` turns by the shoulders, `Ui.scroll` follows the right stick, and the focus comes back to where it was when a page is opened again. What a page draws by hand must do its part:

- Something to press that isn't one of the kit's controls calls `u.sense` with an id of its own and `u.focus_mark` with the same place.
- Nothing may show only under the mouse. `on || d.keyed && d.focus == id` is what counts as pointed at.
- Name what to press with `u.hints` and `u.keycap`. They take `set.cap("jump")`, and the names `Enter`, `Escape`, `Left mouse`, `Right mouse`, `Shift` and `Arrows`, which turn into buttons by themselves.

- A sentence that says what to press is written for keyboard and mouse and shown through `u.told_as(..)`. The pieces it knows are in `game/telling.blood`; a new way of putting it needs a row there.

`game/letters.blood` is a keyboard on the screen. `Ui.field` and `Ui.secret` open it when they are chosen by controller, and it answers with ordinary text and keys. A page with a line of its own sets `u.writing` each frame while someone writes in it. For another device, set `u.ask_keys` in that frame to open it; `Letters.high` says how much of the window it covers.

`game/glyphs.blood` draws the buttons in three styles, all of them our own drawings; `bloodcraft --shot FILE --kit 4` shows every one. `game/aid.blood` has the aim help, which only slows the view down across a creature, and says when a controller shakes.

## Testing

`game/input_tests.blood` holds keyboard and mouse to what they always did; `pad_tests`, `focus_tests` and `letters_tests` see to the rest. A scripted player can plug in a controller of its own, which exists only inside that game: see docs/PLAYTEST.md.
