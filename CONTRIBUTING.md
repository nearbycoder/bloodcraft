# Helping with Bloodcraft

Bugs, ideas, plugins and changes are all welcome.

**The easiest way in is a plugin.** It needs no change to the game: save one file of Blood in `plugins/` while you play, and it is live. See [docs/PLUGINS.md](docs/PLUGINS.md).

**Reporting a bug.** Say what you did, what happened and what you expected, with your system and graphics card. `F2` or `shot` takes a picture. [docs/ISSUES.md](docs/ISSUES.md) lists what we already know. If it is about security, don't open a public issue: use *Security*, then *Report a vulnerability*, on GitHub.

**Changing the game.**

1. Install [Blood](https://github.com/anomalyco/blood) 0.0.19 and SDL3, then run `./play` once.
2. Read [docs/HACKING.md](docs/HACKING.md): where things are, how to add a block or a creature, and what trips people up in Blood.
3. `tools/x check` is quick, `tools/x test` runs the tests, and `tools/x all` runs everything.
4. Send a pull request that does one thing, and say how you checked it. A picture helps when it can be seen.

Only bring in work you made or may share under this project's licences, and nothing from Minecraft, other games, or texture packs. Say so in the pull request if a model made part of it; that is fine, and you answer for it like for the rest. What you send is shared under the [MIT License](LICENSE).

Be kind. People come here to make things.
