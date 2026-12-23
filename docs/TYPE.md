# Type

The interface is set in two faces, stored as one distance-field atlas in `game/native/type.c`:

| Use | Made from | Copyright |
| --- | --- | --- |
| Reading | Commissioner at weight 520, flare 60 | 2019 The Commissioner Project Authors (https://github.com/kosbarts/Commissioner) |
| Titles | Grenze at weight 700 | 2019, The Grenze Project Authors (https://github.com/Omnibus-Type/Grenze) |

Both are under the SIL Open Font License 1.1 (`docs/OFL.txt`), which allows bundling altered forms. The atlas is such a form, so it stays under that license and goes by its own name, Bloodcraft Type.

Reading is for everything but titles. Titles are cut letters, for the names of screens, places and things, at 14 units and up; a letter they lack (Cyrillic, for one) is borrowed from the reading face by itself.

The same atlas holds the interface's icons (`tools/type/signs.txt`, ours) and the game's name for the title screen (`tools/type/wordmark.txt`, ours). Both are plain lists of shapes, explained in `make.c`. `python3 tools/type/sheet.py game/native/type.c out.pgm` shows every icon at four sizes. A new icon goes at the end of `signs.txt` and of `SIGNS` in `game/signs.blood`.

To change it, build `tools/type/make.c` (its first lines say how) and commit what it writes. It covers English, Western and Central European letters and basic Cyrillic. `game/type.blood` reads it.

## The icon

The B of the name, cut from bone, with an ember in it. `tools/icon.py` draws it and writes every file made from it: `assets/icon.svg` and `assets/icon/` for the application menu and the package, `assets/icon.icns` for macOS, `game/native/icon.c` for the game's window, `assets/social.jpg` for GitHub's preview, and the website's own set in `site/`. Change the drawing there and commit what it writes. Sizes 16 and 32 have a simpler drawing of their own, because the large one turns to mush there.
