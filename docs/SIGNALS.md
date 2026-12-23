# Signals

A pulse has a strength from 0 to 15. **Nerve** carries it and it fades by one per block; **sheathed nerve** does the same but never joins plain nerve, so two lines can run side by side or cross. Everything happens in beats, ten a second, and each gate takes one beat.

Right-click a block to use it or to walk through its choices; sneak to build against it instead.

| Gives a pulse | |
| --- | --- |
| `bone_lever` | on or off |
| `knuckle_button` | one second |
| `tread_plate` | while a person, creature or dropped item is on it |
| `sun_eye` | daylight, or darkness |
| `prowl_eye` | stronger the nearer something alive is, up to ten blocks; anything, creatures only or people only |
| `gut_eye` | the machine it touches: running, how full, or how much power |

Gates point away from whoever places them. The back and the two sides are inputs, the front is the output.

| Gate | Gives |
| --- | --- |
| `and_gate` | 15 when everything attached has a pulse |
| `or_gate` | 15 when anything has; use it to make a faded pulse strong again |
| `not_gate` | 15 when nothing has |
| `latch_gate` | Hold: the back sets it. Flip: each new pulse from the back turns it over. A side clears it |
| `weigh_gate` | compares the back with the stronger side: at least, equal, or the difference |
| `tally_gate` | how many pulses the back has had, starting again after 1 to 15; a side clears it |
| `slow_gate` | the back's pulse 0.2 to 1.6 seconds later, strength kept |
| `heart_clock` | a steady beat, 0.4 to 10 seconds; any input holds it still |

| Acts on a pulse | |
| --- | --- |
| `pulse_lamp` | shines as strongly as its pulse |
| `muscle` | pushes up to 12 blocks one along. Rootbed and machines don't move, and it waits rather than crush a person |
| `grip_muscle` | also pulls back as many as it pushed |
| `door_sinew` | opens every `membrane` joined to it, and won't close on anyone |
| `spitter`, `setter` | throws out, or places, one item from what you loaded it with or from the machine or box behind it |
| `gnawer` | breaks the block in front, into the box behind it if there is one |
| `throat` | one of 25 notes; what it stands on changes its voice |
| `bridle` | a machine it touches only runs while there is a pulse |

What acts faces whoever places it.

## Signals in a block of your own

Three calls in `core` are all a new block needs. A level is 0 to 15.

| Call | |
| --- | --- |
| `g.heard(x, y, z)` | the strongest pulse reaching that place from any side. Any block may ask, with nothing set up |
| `g.heard_on(x, y, z, face)` | the same for one side, so a block can tell its inputs apart. Faces 0 to 5 are up, down, +x, -x, +z, -z |
| `g.give_signal(x, y, z, level)` | the block there gives that pulse to all six neighbours until it gives another. False if its type can't |

To give, a block's type says so once, where it is registered, whatever its role or shape:

```
r.blocks.push(Block { name: "sensing_rail", ..., signs: Signs.own(SENSING_RAIL) })
```

A block with several looks puts the first look's id in all of them. Changing look or state bits then keeps its pulse; swapping it for another block ends it. Then, in the block's own tick:

```
let go = g.heard(x, y, z) > 0                               // a holding, switching or powered rail
let _ = g.give_signal(x, y, z, if cart_here { 15 } else { 0 })     // a sensing rail
```

- Call them as often as you like. Giving the same level twice does nothing.
- What you give reaches nerve within a beat, 0.1 s.
- A block hears its own pulse coming back along nerve. If it both gives and listens, listen on one face with `heard_on` and take the output from another.
- Two such blocks side by side hear each other, as levers would.
- What a block gives is saved with the world. `signal X Y Z` shows it as `level=`, and what it hears as `heard=`.
- Whenever what it hears changes, plugins get `signal BLOCK X Y Z LEVEL`. They make such blocks with `defblock NAME role=signal flow=both`.
- `g.set_signal(x, y, z, level)` gives from any place at all with nothing registered, but the signal stays when the block goes, until you set it to 0.

Machines need none of this: set to run with or without a signal at their screen, they obey whatever nerve, lever or gate touches them.
