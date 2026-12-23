# Changing how you look

What you wear is one small text file, `skins/me.skin`. Everything below changes that file, so all of it mixes: put on a ready-made look, nudge a color by hand, open the file in an editor.

| Way | How |
| --- | --- |
| By hand in the game | `Character`, in the main menu and behind Escape: ready-made looks, colors, shape, hats and horns on or off |
| In any editor | Save `skins/me.skin` and the character changes while you play. [SKINS.md](SKINS.md) is the format, on one page |
| From a picture | `/skin import FILE.png`: a 64x64 or 64x32 skin of your own, or our 128x128 picture |
| From a terminal | `bcraft skin ...` takes the same words, whether or not the game is running |

The figure on the page is yours to look at: drag to turn it, or press Enter on it for an eighth of a turn; let it walk or stand; and put something in its hand, from what you carry or a pick, a blade, a bow and a lantern. With *Reduced motion* on it stands still until you ask it to walk.

## Commands

    skin undo | random | list | status
    skin wear NAME             one of the list
    skin save NAME             keep this one under a name
    skin import FILE.png       skin export FILE.png       skin picture [FILE.png]
    skin hide | show [PLAYER]  others' own skins, on your screen only
    skin near                  who around you wears what

## Agents

An agent that works from outside can dress you: over MCP with `read_skin` and `wear_skin`, which answers with a picture or with the mistakes; or by writing the file, `bcraft skin check FILE.skin` and `bcraft skin picture FILE.skin OUT.png`.

## Others see it

Your skin goes to the server when you join and whenever it changes, at most 30 KB, and from there to everyone near you, once each. It comes with you to every world. A server never sends you a file, only colors, sizes and boxes, and a skin can't change how big a target you are.

- `rule skins off` turns everyone's own skins off in a world.
- `skin reset NAME` takes one player's skin away until `skin allow NAME`. Moderators can do both.
- `skin hide` is for you alone.

The bytes are described in `core/skin_pack.blood` and the messages in `core/wardrobe.blood`.
