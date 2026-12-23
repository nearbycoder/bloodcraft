# Downloads, and the systems they are for

## Making them

`tools/package` makes a folder and a `.tar.gz` for the system it runs on. The ones people download are made by `.github/workflows`:

- `ci.yml` runs for pull requests and for `main`. It builds the three packages, tries each with `tools/release/try` on a computer that never saw the source, and runs the tests that fit there. The pictures it takes are kept with the run for a week: look at them.
- `release.yml` runs for a tag such as `v0.2.0`. It does all of the above, adds `SHA256SUMS.txt`, and leaves a **draft** release. Read it, look at the pictures, then publish it.

The Linux packages are built in Debian 11, set up by `tools/release/debian`, so they start on any system with glibc 2.31 (2020) or newer. SDL3 (`tools/release/sdl`), Blood (`tools/fetch-blood`) and tailcat (`tools/fetch-tailcat`) are downloaded from their makers' releases and checked against sums kept in those files. To move to a new version, change the number and the sum together.

Build in a folder whose name says nothing about you. `tools/package` refuses to pack anything that has a home folder in it.

## What is Linux and what is macOS

Both use the same code. `game/native/port.h` has the few calls that macOS spells differently, and `game/package.blood` says what to link. macOS stops at OpenGL 4.1, so anything newer than 3.3 needs a way round it, as in `arena.c` and `pelt.c`; ask for such a call with `SDL_GL_GetProcAddress` and never by name, or the game won't link there. No shader may use more than 16 textures.

The app isn't signed with an Apple developer account, so a Mac refuses it until its owner allows it. README.txt in the package says how. Signing needs a paid account and its keys in the repository's secrets.

## Windows

There is no Windows version, and none has been started. It would take:

1. **Blood on Windows.** Its support is experimental and 0.0.19 has no Windows download, so the compiler has to be built from source, with Visual Studio's tools. Players would need all of that too, but only to write plugins.
2. **The C files in `game/native`.** Those that draw should mostly carry over, since SDL3 and OpenGL are there, except that every OpenGL call after 1.1 has to be looked up when the game starts. The rest is written for Unix and needs a second version: sockets (`net.c`, `steady.c`), the control socket and who may use it (`host.c`), starting and ending helpers (`plug.c`, `tunnel.c`).
3. **Plugins that crash.** `plug.c` runs each plugin on a stack of its own and abandons it by signal when it crashes or never ends. Windows has no such signals. Fibers and structured exceptions could do it, and that is the riskiest part.
4. **The scripts.** The launcher, `./play` and the packaging are bash.

Until then, the Linux version may run under WSL 2 with WSLg. Nobody has tried it.
