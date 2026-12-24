# What Bloodcraft uses from others

Bloodcraft is under the [MIT License](LICENSE). Its world, creatures, textures, interface and code were made for it. These parts come from others, or were made with their work:

| What | Where | Licence |
| --- | --- | --- |
| [Blood](https://github.com/anomalyco/blood), the language: its standard library and its `image` and `zip` packages are compiled into the game | fetched when building | MIT, with the [notices of its own parts](https://github.com/anomalyco/blood/blob/dev/THIRD-PARTY-NOTICES.md) |
| [SDL3](https://www.libsdl.org): window, input and sound | your system's; a packaged copy brings one in `lib/` | zlib |
| [Emscripten](https://emscripten.org) with the C library [musl](https://musl.libc.org) and LLVM's compiler-rt | only in the version for browsers, compiled into it | MIT, and Apache 2.0 with LLVM's exception for compiler-rt; the texts are in its `licences.txt` |
| Microsoft's `vcruntime140.dll` | only in the downloads for Windows | Microsoft's terms for [files that may be passed on](https://learn.microsoft.com/visualstudio/releases/2022/redistribution); it is not under MIT |
| [Inno Setup](https://jrsoftware.org/isinfo.php) by Jordan Russell | makes the installer for Windows, which contains a part of it | [its own licence](https://jrsoftware.org/files/is/license.txt), free for any use |
| Letters made from [Commissioner](https://github.com/kosbarts/Commissioner) and [Grenze](https://github.com/Omnibus-Type/Grenze) | `game/native/type.c`, see [docs/TYPE.md](docs/TYPE.md) | SIL Open Font License 1.1, in [docs/OFL.txt](docs/OFL.txt). This part is not under MIT. |
| [tailcat](https://github.com/tailscale/tailcat), the helper behind invite codes | a separate program beside the game in every download; the Mac's is built from its source by `tools/release/tailcat` | BSD-3-Clause, kept beside it; what it is made of is in [docs/tailcat-notices.txt](docs/tailcat-notices.txt) |
| [AppImage runtime](https://github.com/AppImage/type2-runtime) | the first part of the `.AppImage` downloads, as released | MIT, with parts under other licences, see [tools/release/appimage-license.txt](tools/release/appimage-license.txt) |
| Music made with the open model [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5) | `audio/`, see [docs/AUDIO_CREDITS.md](docs/AUDIO_CREDITS.md) | the model is MIT; no model is included |

No texture pack is included. Those you add keep their makers' licences.

Bloodcraft is not affiliated with Mojang or Microsoft. Minecraft is a trademark of Microsoft; the name appears only to say which texture packs can be read.
