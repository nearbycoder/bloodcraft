# Factories

Everything here is a command, so a plugin needs no code for it: `sdk.run` the lines when it loads. `plugins/foundry.blood` is a whole tech tree written this way. Define the block or item first (`defblock`, `defitem`), then say what it does. Defining something again changes it in place, also where it already stands.

![A windmill turning a grindstone, powered machines on one cable, and belts sorting ore into crates](shots/factory-belts.png)

## Machines

    defblock crusher paint=brick base=6a5a5e accent=c84050 hard=2
    defmachine crusher in=1 out=2 store=1200 plugs=3 look=drum,lamp title=Crusher
    defprocess crusher hemite_dust 2 = hemite_ore 1 secs=3 power=20 bonus=sunshard_dust:1:0.05

`in` and `out` are slots, `store` is how much power it holds, `plugs` its upgrade slots. A machine with slots and no job is a box. `power=` in a process is per second.

A process takes up to three items and a fluid, and leaves an item, a `bonus=ITEM:COUNT:ODDS` and a fluid (`fluid=NAME:N`, `gives=NAME:N`). Write `none 0` for an item it doesn't need. It only starts when everything it makes has room, so nothing is ever lost.

| To make a machine | write |
|---|---|
| make power | `makes=60` with `fuel=burn`, `fuel=sun`, `drink=spirit:40` or `strain=6` (a dynamo) |
| store power | `battery=yes` |
| burn fuel to work | `fuel=burn` and an extra slot in `in=` |
| turn shafts | `mover=wind\|flow\|hand\|power\|fire\|fluid turns=SPEED force=FORCE` |
| be turned by one | `strain=FORCE pace=SPEED`; at twice the pace it works twice as fast |
| hold fluid | `tank=64000`, or `tankin=` and `tankout=`; several with commas |
| draw liquid from the world | `pump=500 tankout=4000` |
| carry things | `arm=SECONDS grip=COUNT in=1`: takes from behind, puts in front |
| dig | `bore=RADIUS bite=SECONDS out=9` |
| use power without a process | `draw=PER_SECOND` |

`look=` gives it moving parts, several with commas: `fire drum press fan lamp screen drive heart bore vat sail wheel crank`, or `none`. `smoke=yes` lets it smoke while it works.

## What joins them

| | |
|---|---|
| `defwire BLOCK rate=` | power, per second |
| `defpipe BLOCK rate=` | items: from machines to machines that want them, then to boxes |
| `deftube BLOCK rate=` | fluids; 1000 is one block of it |
| `defbelt BLOCK rate= form=belt\|splitter\|sorter` | items in the open, `rate` cells a second. A belt leading away from a machine takes what it makes; one leading into it delivers. Right-click a sorter with the thing that should go straight on. |
| `defshaft BLOCK rate= form=rod\|cog\|great\|pinion\|gearbox` | turning; `rate` is the force it bears |
| `deflink BLOCK` | a store network |

Give these `shape=rig` and the game draws them as belts, cables and gears instead of cubes.

**Turning.** Force times speed is what a mover gives, and strain times speed what a machine takes. A line asked for more than it has stands still. Cog meets cog at the same speed; a great gear turns a pinion twice as fast. Neighbouring gears turn opposite ways, and a ring of them that can't is stuck. Boxes turn corners.

## Carts

A cargo cart waits at a `loadrail` while anything still fills it, and at a `droprail` while anything still empties it, then rolls on 1.2 seconds after the last thing moved. A belt that ends at the rail, an arm that faces it, a duct that touches it and a box beside it all count. Parcels bound for a cart that has gone turn round and go to whoever else wants them.

## Stores

`drive=COUNT` keeps things. `post=heart` wakes a network and needs power (`draw=`). `post=desk` shows and searches it. `post=send` takes in what its neighbours have made, `post=fetch` hands out what its filter names, `post=scribe` makes what it has been taught: by hand recipes, or in a machine standing beside it, working out every step between. A fetcher asks a scribe for what has run out.

## Settings

Everyone can change these at a machine's screen; the commands are for plugins.

By hand, all of this is on a machine's **Setup** page (sides, on a small copy of it that turns) and its **Makes** page (what to make). **At work** shows what it is doing, or in plain words why it stands still.

`side X Y Z east|west|up|down|south|north both|in|out|shut` · `gate X Y Z always|with|without` a signal · `filter X Y Z ITEM..` · `pin X Y Z ITEM` (make only this) · `plug X Y Z ITEM` · `turn X Y Z SIDE` · `learn X Y Z ITEM..` · `shelf X Y Z` · `order X Y Z ITEM N` · `fluid X Y Z NAME N` · `crank X Y Z`

A machine has a signal while a nerve, a lever or a gate's front touches it. `signal X Y Z 0..15` puts one in any place by hand; in the engine that is `Game.set_signal`, and `Game.unit_level` says how full a machine is, 0 to 15. See docs/SIGNALS.md.

`defupgrade ITEM speed= power= luck=` makes an item an upgrade; several multiply.
