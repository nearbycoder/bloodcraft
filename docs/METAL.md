# Is a Metal path worth it?

A study, not a plan. Nothing here is built. Written 23 December 2026, before anybody measured the game on a Mac with a graphics chip.

On a Mac the game draws with OpenGL 4.1. Apple declared it outdated in 2018, and on Apple's own chips it is a layer over Metal. It won't get better, and one day it may go. The question is what we would gain by leaving it now.

## What the numbers must say first

The performance test (Settings, or `bloodcraft --trial`) on a real Mac answers this. Compare a frame's main-thread time with the chip's time:

- **The chip is the slow one** (large windows, fewer pixels help at once): Metal draws the same pixels with the same chip. Expect little. The cure is fewer and cheaper pixels: the automatic size and lighter shaders.
- **The main thread is the slow one**, in `draw`: the layer is dear for each call. Since the land takes 7 calls a picture instead of 1874, much of that should be gone already. If more than about 4 ms are left, a Metal path pays.
- **Single frames hang** while land loads or shaders are first used: the layer waits or compiles. Metal cures that, if written with care.

## The three ways

| | A. Stay, and tune | B. ANGLE over Metal | C. A renderer on SDL's GPU interface |
| --- | --- | --- | --- |
| What | OpenGL 4.1 as now | Our OpenGL ES 3.0 path, translated to Metal by Google's library, as Chrome does | Our own second renderer; SDL talks to Metal |
| Work | done, small steps | 1 day to try, 1 to 2 weeks to ship | 2 to 3 months, then twice the work for every new effect |
| Main thread | unknown until measured | could be better or worse | best |
| Pixels | same | same, or slightly better | better if the passes are joined for a tile-based chip |
| Risk | Apple removes OpenGL | a large library we don't control; known slow cases | two renderers that drift apart |

The times are for a person who knows the renderer. They are guesses.

### B. ANGLE

What speaks for it, read in [its Metal backend](https://chromium.googlesource.com/angle/angle/+/refs/heads/main/src/libANGLE/renderer/metal/DisplayMtl.mm):

- It offers OpenGL ES 3.0, which our phones already use, on macOS 10.14 and later, on every Apple chip and on Intel Macs of Metal's first Mac family.
- It has the things ES 3.0 lacks and we ask for by name: drawing from another first corner (`EXT_draw_elements_base_vertex`), clip distances (`APPLE_clip_distance`), two colors for one place (`EXT_blend_func_extended`).
- It has `EXT_multi_draw_indirect`, which would let ES draw all land in one call, as OpenGL 4.3 does. We don't ask for it yet.
- SDL can open it: ask for an ES profile and set `SDL_HINT_OPENGL_ES_DRIVER` and `SDL_HINT_EGL_LIBRARY`.
- The licence is BSD: ship the text, nothing else.

What speaks against it:

- Its timer says nothing about points in time (0 bits), only about spans, so our clock would have to change, or we go on timing by hand.
- Buffer textures were not in the list, so the table for land would not work there. Multi-draw indirect would take its place.
- In October 2025 people reported [WebGL games that stutter with its Metal backend and not with OpenGL](https://groups.google.com/g/angleproject/c/fzOgBCPtpnU) on an M4 and an M3. One developer suspected indexed draws, which is all we do. No cause was named in the part we could read.
- Nobody offers signed builds for our use. We would build it in a workflow of our own (Google's build tools, a long build), sign both libraries with the rest of the app, and keep it up to date. How large they are was not found out; look at it in the trial.

### C. SDL's GPU interface

Read in [its header](https://raw.githubusercontent.com/libsdl-org/SDL/main/include/SDL3/SDL_gpu.h) and [its Metal part](https://raw.githubusercontent.com/libsdl-org/SDL/main/src/gpu/metal/SDL_gpu_metal.m), in part only:

- It comes with the SDL we already ship and would serve Vulkan and Direct3D 12 as well.
- No blending with two colors was found. Our colored glass needs it, so glass would be drawn in two passes or read the picture behind it.
- Clip distances are an option of the device; the view through a gate needs them.
- Several indirect draws in one call are a loop of single ones in its Metal part. That is cheap in Metal, unlike in OpenGL.
- Our shaders are text put together while the game runs, with settings and shader files of the players' own. All 37 programs would have to be translated on the player's computer (GLSL to SPIR-V to Metal), which means shipping a compiler, or players' shader files stop working on Macs.
- About 700 OpenGL calls in 1,500 lines of C would get a twin.

## What we would do

1. Land the cures in OpenGL, then have the performance test run on a real Mac.
2. If the main thread's `draw` is under 4 ms and nothing hangs: stay with A and look again when Apple says more about OpenGL.
3. Otherwise try B for one day. C only if B fails and Macs matter enough for a second renderer.

## A one-day trial of B

- Morning: build ANGLE for arm64 with only the Metal backend, or, for the trial alone and never to ship, use the two libraries out of an installed Chromium. Put `libEGL.dylib` and `libGLESv2.dylib` beside the program.
- Start the game with `BLOODCRAFT_ES=1` and the two SDL hints set. The first line it prints says what the library offers.
- Midday: run the performance test three times with OpenGL and three times with ANGLE: same Mac, same window, same fixed size (`display scale 50`).
- Afternoon: let ES use `EXT_multi_draw_indirect` in `game/native/arena.c` (about 20 lines) and measure again.
- Worth going on if the main thread's `draw` is at least a third shorter, or the worst frame while flying is halved, and the pictures match. Otherwise stop, and write down the numbers here.

It needs a Mac with a graphics chip and somebody at it. GitHub's Macs can show that it starts and draws the same picture, not how fast it is.
