<img src="assets/icon.svg" width="64" height="64" alt="">

# Bloodcraft

A sandbox made of blocks, in a world that is alive. You dig, build, farm, fight and make machines under a red sky, alone or with friends. It is written in [Blood](https://github.com/anomalyco/blood), and its world, creatures, art and sounds are its own.

![A scene from Bloodcraft](docs/shots/qa-readme.png)

**[bloodcraft.app](https://bloodcraft.app)** · [Downloads](https://github.com/nearbycoder/bloodcraft/releases) · [Write a plugin](docs/PLUGINS.md) · [Help out](CONTRIBUTING.md)

## Play

To try it with nothing to install, open [bloodcraft.app/play](https://bloodcraft.app/play/) in your browser. That is an early version for one player, without plugins, companions or texture packs.

For the whole game, get a [download](https://github.com/nearbycoder/bloodcraft/releases), with nothing to build. Those for macOS and Windows begin with v0.2.0.

- **macOS** 15 or newer, on a Mac with an Apple chip: open the `.dmg` and drag Bloodcraft to Applications.
- **Windows**, 64-bit: run the `-setup.exe`, or unpack the `.zip` and start Bloodcraft in it.
- **Linux**, 64-bit Intel, AMD or ARM: make the `.AppImage` executable and start it, or unpack the `.tar.gz` and start Bloodcraft in it.

To build it yourself you need [Blood](https://github.com/anomalyco/blood) 0.0.19, a C compiler, and SDL3 and OpenGL with their headers. On Linux and macOS, in a terminal, once:

    git clone https://github.com/nearbycoder/bloodcraft
    cd bloodcraft
    ./play

It builds the game the first time, which takes some minutes, then opens it. That first time needs the internet, for two small libraries Blood keeps in its own cache. It never installs anything: if something is missing, it tells you what and stops. After that you can start it like any other program:

- `tools/desktop` adds Bloodcraft to your application menu. `tools/desktop --remove` takes it out.
- `tools/package` makes a folder and a `.tar.gz` that start with a double-click on another computer of the same kind, with nothing to build.

Everything else happens in the menus.

**Keys, controller or fingers.** Mouse and keyboard, a [controller](docs/CONTROLS.md) and a [touchscreen](docs/TOUCH.md) all play the whole game, and the screen shows the buttons of whichever you used last.

**Start a world.** Choose *New world*, give it a name, pick *Survival* or *Creative*, and press *Make it and play*. That choice is for good: a world never changes from one to the other. *Continue* takes you back to the last one you played.

**Play with friends.** Under *Who can play*, choose *Friends on my network*, with a password if you like. You can also open a world while you are in it: press `escape`, then *Friends*. That page shows the address to give them. Your friend chooses *Servers*, then *Add a server*, and types it; worlds on the same network are listed there by themselves.

**Friends who live elsewhere** join with an invite code. In your world press `escape`, then *Friends*, then *Invite code*, and send them the code. They choose *Servers*, then *Add a server*, and paste it. They need no address and no account, and neither of you changes a router. What you send each other is encrypted from end to end. The code works like a password, so give it only to people you want there. This uses a small helper program, [tailcat](https://github.com/tailscale/tailcat): every download of the game brings it, and it runs only when you host or join this way. [docs/ONLINE.md](docs/ONLINE.md) says what else is good to know.

### Your first day

You start with nothing, and nights are cold. The corner of the screen says what to try next, and `j` opens the whole journal.

1. Hold the left mouse button on a tree trunk until the ribwood comes loose. Take five or six.
2. Press `e`. The list on the right grows as you find things, and a click makes one: planks, then splinters, then a rib pick.
3. Dig into the ground until you reach bonestone, and make a bone pick. Look for dark clots of coal.
4. Coal and splinters make emberlamps. Put one down before dusk: light keeps you warm and keeps most creatures from appearing.
5. If you die, your things wait under a cairn where you fell, and a marker shows the way.

Later on, a gate of bone takes you to another realm, across your world, or to a friend's server: [docs/GATES.md](docs/GATES.md) shows how to build one.

The keys are in [docs/CONTROLS.md](docs/CONTROLS.md), and on the pause screen. What can be set, and the commands for it, in [docs/SETTINGS.md](docs/SETTINGS.md).

### Texture packs

Bloodcraft paints its own textures. If you have a texture pack for Minecraft's Java edition, put the folder or `.zip` in `packs/` and press `p` in the game. Textures with no match keep our art. No pack is included, and you need the right to use the ones you bring.

## Where things are kept

When you run it from this folder, worlds, packs, plugins and pictures are beside it, in `worlds/`, `packs/`, `plugins/` and `shots/`. A download keeps them in `~/.local/share/bloodcraft` on Linux, `~/Library/Application Support/Bloodcraft` on a Mac and `%LOCALAPPDATA%\Bloodcraft` on Windows.

## Make it yours

**Plugins** are single files of Blood. Save one in `plugins/` while you play and it is live within a second, for everyone in your world. They can add blocks, creatures, machines and rules. A plugin that breaks is stopped, and the game goes on. They need the Blood compiler. Start with `.build/bcraft new NAME` and [docs/PLUGINS.md](docs/PLUGINS.md).

**Companions** are AI helpers with a body in the world. Press `c` and tell yours what to build. This runs a coding agent that you have installed and signed in to on your own computer, with your own account and at your own cost. Only a world's owner and admins can direct one.

**The command line.** Press `/` in the game, or use `.build/bcraft` from a terminal while it runs:

    .build/bcraft help
    .build/bcraft fill ~-3 ~-1 ~-3 ~3 ~-1 ~3 ribplank
    .build/bcraft plugins

**MCP.** `.build/bcraft mcp` lets any MCP client, such as Claude Code, see and change the running world:

    claude mcp add bloodcraft -- "$PWD/.build/bcraft" mcp

## Advanced: options

    ./play --world attic                        open or make a world by name
    ./play --world attic --creative             make it creative (only when it is new)
    ./play --password WORD                      open it to others, with a password
    ./play --far                                open it to friends anywhere, by invite code
    ./play --join 192.168.1.20 --password WORD  join someone, by address or by invite code
    ./play --server --world attic               host with no window; Ctrl+C saves and stops
    ./play --help                               all of them

## Limits

- It needs OpenGL 3.3. Nobody has played the Mac or Windows version on a real computer yet: machines tried them on GitHub's, without a graphics card. Tell us how it goes on yours. The Windows one isn't signed, so Windows may say "Windows protected your PC": press *More info*, then *Run anyway*, if you got it from here and its sum matches `SHA256SUMS.txt`.
- Invite codes meet through Tailscale's free relays, which are slow when busy and not promised to be up. Two homes far apart haven't been tried yet.
- Every connection between players is encrypted, but the design is our own and nobody outside the project has reviewed it. [docs/SECURITY.md](docs/SECURITY.md) says how to host safely.
- It is young. It saves by itself every minute and when you leave. See [docs/ISSUES.md](docs/ISSUES.md) for what we know is wrong.

To work on it, read [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/HACKING.md](docs/HACKING.md).

## Licence

Bloodcraft is open source under the [MIT License](LICENSE). [THIRD_PARTY.md](THIRD_PARTY.md) lists what it uses from others. It is an original game, not affiliated with Mojang or Microsoft; Minecraft is a trademark of Microsoft.

Created in [T3 Code](https://t3.codes).
