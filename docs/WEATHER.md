# Weather, particles and feel

## Weather

Weather is asked of a place, never of the world. Fronts are born upwind of a player, drift with the wind, pass and end; the server decides and clients move the same fronts themselves (`core/weather.blood`).

    weather                          what is overhead
    weather NAME [SECONDS]           rain thunder petals ashfall snow blizzard shimmer fog gale, or clear
    wind DEGREES FORCE [SECONDS]     0 blows toward -z, 90 toward +x; FORCE from 0 to 1.5
    lightning X Y Z                  strike here
    rule weather off                 no new fronts
    defweather NAME falls=PARTICLE thick= wet= chill= cloud= fog= heat= thunder= gale= tint=RRGGBB land=moor,ash weight= reach= cold_as=

`cold_as` names what it turns into over cold land, as rain becomes snow. Lightning looks for height, metal and machines, fuses sand, and raises the event `lightning X Y Z`.

What rules should ask, with `g` a `Game`:

| Call | Answer |
| --- | --- |
| `air_at(p)` | everything at once: thick, wet, cloud, fog, heat, thunder, gale, chill, tint |
| `wind_at(p)` | blocks a second with gusts; grass, leaves and particles use the same one |
| `rain_on(x, y, z)`, `roofless(x, y, z)` | rain reaching a cell, 0 to 1; whether anything covers it |
| `sun_at(x, y, z)`, `sun_share(x, z)` | sunlight for solar machines |
| `grow_rate(x, y, z)`, `fire_risk(x, y, z)` | factors, 1 on a plain day |
| `chill_at(p)`, `gloom_at(p)`, `light_out(p)` | warmth lost a second, darkness, daylight that is left |

## Particles

    particle KIND X Y Z [to=X,Y,Z] [n=] [color=] [block=] [size=] [life=] [speed=] [spread=] [glow=]
    defparticle NAME sprite= color= size= grow= life= speed= spread= fall= drag= glow= wind= sway= lands= n=

`to` is the far end of a `beam` or `bolt`, and a push for anything else. Sprites: soft spark shard drop flake petal leaf ring beam bolt smoke star splash wisp.

In rules call `g.puff(Puff { kind: P_EMBER, at, n: 12 })` to show it to everyone near, or `g.mote(..)` on a client for its own eyes. Each particle is written to the graphics card once, at birth; the shader works out its flight from its age, so 50,000 are one draw. There is room for 65,536 at a time, and the oldest give way. `game/ambient.blood` adds what land and weather give off by themselves. It goes by paint, shape and glow, so new blocks join in. Rain walks its whole path before it is born, so it can't fall through a roof.

## The hand and held things

`game/held.blood` gives every item a shape from its kind and name (`_pick`, `_tiller`, `axe`, `spade`, `bow`, `spear`, `dart`, `stew`, `draught`, `seed`, ...), in the hand and on the ground. Blocks use their textures. To give an item a shape of its own, add a branch in `draw_item`, made of `tube_shape`, `egg_shape` and `textured_box` from `game/stuff.blood`. Thrown and shot things take their pose from what they are, not their name. `fit_of` in `game/worn.blood` says how big it is in a fist. The same shape is in your own hand and in other players' (`draw_near`); beyond 18 blocks `draw_held` draws a few bars instead.

The arm is the player's own body, skin and sleeve: `core/hands.blood` moves it, `game/firsthand.blood` draws it, and `game/hand.blood` throws the chips and crumbs.

## Comfort

    feel                                               what is on
    feel shake|flash|particles|hand|shimmer VALUE      0 turns it off, 1 is usual, up to 1.5

Kept in `feel.txt`. Only heavy blows and blasts shake the camera at all.
