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
