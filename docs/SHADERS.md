# Shaders

A shader is one text file in `shaders/`. It can change the shape of the world, its surfaces, its light, its air, its sky and the finished picture, or any one of them. F6 tries the next one. In the console:

    shader                 what is on, its knobs, and what there is
    shader neon            wear one
    shader off             take it off
    shader GLOW 2          turn one of its knobs

`--shader NAME` starts the game with one on. Shaders are yours alone: they change nothing on a server, and other players don't see them.

**Save the file while playing and the picture changes at once.** A mistake is named in the chat with its line number, and the last working version stays on.

## The smallest one

    // Everything a little older.
    //@ picture
    vec3 picture(vec3 c, vec2 q) {
        float g = dot(c, vec3(0.3, 0.6, 0.1));
        return mix(vec3(g), c, 0.4) * vec3(1.1, 1.0, 0.85);
    }

Save it as `shaders/old.glsl` and type `shader old`. The first comment is its description.

## Parts

The language is GLSL 3.30. A line starting with `//@` begins a part; leave out what should stay as it is. Lines before the first part are shared by all parts.

| Part | Function | Gets, and gives back |
|---|---|---|
| `//@ shape` | `vec3 shape(vec3 p)` | a corner's place in the world; where to draw it instead. Shadows and what you can touch stay put |
| `//@ paint` | `vec3 paint(vec3 color, vec3 n, vec3 world, vec2 uv)` | a surface's own color before light falls on it |
| `//@ light` | `vec3 shade(vec3 lit, vec3 color, vec3 n, vec3 world)` | the lit color, and the surface's own |
| `//@ air` | `vec3 air_look(vec3 hazed, vec3 bare, vec3 world)` | the color with and without haze |
| `//@ sky` | `vec3 heaven(vec3 c, vec3 d)` | the sky in direction `d`; also what haze and liquid mirror |
| `//@ picture` | `vec3 picture(vec3 c, vec2 q)` | the finished color, 0 to 1, at `q`, 0 to 1 from the lower left |

All but `picture` work in linear light, where 1.0 is a sunlit white wall and lamps go higher.

## Settings

    //@ knob NAME 1.0 0 3 what it does     a number you can turn while playing: start, lowest, highest
    //@ exposure 1.0                       a fixed brightness, instead of eyes that adapt
    //@ shafts 0                           how much of the sun's shafts and dust to keep, 1 is all

## What you can use

- `world`, `p` and `eye` are measured from a round place nearby, since far from the middle of the world a number on the graphics card is too coarse for a blade of grass. Within 12,000 blocks of the middle that place is the middle itself. `world + far_home.xyz` is the true place anywhere; ask for it only when a pattern must not change as somebody travels past, for it is coarse far out.
- `noise`: a texture that repeats, four kinds of roughness in `rgba`. `texture(noise, world.xz * 0.05).r`
- `clock.x` seconds, `eye.xyz` the camera, `fwd.xyz` where it looks, `sun.xyz` toward the light and `sun.w` how much day it is, `star.xyz` toward the sun itself, `mood.x` the Red Hour, `clock.w` lightning, `key.w` how far an eclipse has come, `omen` the color a world event gives the sky and how far, `fog.w` how open to the sky you are, `air.z` rain, `screen` the size in pixels and one over it. `Frame` in `game/light_shaders.blood` has them all.
- `sky(d)` in every part that draws the world.
- In `paint`, `light` and `air`: `#ifdef STAGE_BLOCKS`, `STAGE_BODIES` (creatures, players, your hand) and `STAGE_LIQUID` tell what is being drawn.
- In `picture`: `see(q)` the picture anywhere (when averaging many points, `raw(q)` and one `develop(sum)` at the end cost far less), `far(q)` blocks from the eye, `place(q)` the point in the world, `facing(q)` which way its surface faces.

Lines shared by all parts can't use `fwidth`, `dFdx` or `gl_FragCoord` if the file has a `shape` part. A loop that never ends can freeze the graphics card, so always give loops a fixed length.

## Included

`ink` `toon` `neon` `pixel` `watercolor` `winter` `abyss` `planet` `terminal` `thermal`. Copy one and change it.
