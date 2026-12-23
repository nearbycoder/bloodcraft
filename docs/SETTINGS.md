# Settings

Everything is in the main menu and in the pause menu, by mouse, by keyboard, by controller and by touch, and most of it is also a command: type it in the console, or `bcraft display ...` from a terminal. A page asks for the same command, so the two can't disagree.

| Page | What | Command | Kept in |
| --- | --- | --- | --- |
| Play | name, mouse, walking sway | | `settings` |
| Comfort | shaking, lightning, particles, hand sway, heat haze | `feel NAME 0..1.5` | `feel.txt` |
| Display | window, screen, resolution, refresh rate, render scale, V-sync, limits | `display ...` | `display` |
| Picture | appearance, field of view, distance, interface size, detail | `appearance ...`, `gfx ...`, `art N` | `settings`, `gfx.txt` |
| Shaders | a picture of each file in `shaders/`, and its knobs | `shader ...` | `shader.txt` |
| Sound | volumes, what plays now, how often and which music, speakers, silence behind other windows | `volume ...`, `music ...`, `sound device ...` | `volume`, `settings` |
| Keys | every key | | `settings` |
| Touch | where a tap aims, how far a swipe turns, the buttons' size, clearness and places, left hand, small knocks | | `settings`, lines beginning with `touch.` |
| Controller | how its buttons are drawn, its sticks and triggers, rumble, aim help, and what each button does pressed and held | | `settings`, lines beginning with `pad.` |

## Display

    display                             what is on, and what every screen offers
    display mode window|borderless|full
    display screen 2                    or its name
    display size 1920x1080@60           of the window; of the screen itself when full
    display scale 40..200 | auto [FPS]  auto alone holds the rate of the screen
    display sync off|on|adaptive
    display limit 30..1000|off          display away 5..1000|off     the same behind another window
    display keep | back

**Is it slow?** In the main menu, Settings, Display, **Test the speed**. It takes about a minute in a world of its own, which is thrown away: it opens, looks around, digs and flies, with your settings on your screen. Then a page says how many pictures a second there were, how long the slowest took, and whether the graphics chip or the processor holds it back. **Copy the results** puts all of it on the clipboard as text, for a bug report: the computer, the screen, the settings and the times, but no names and no folders. From a terminal: `bloodcraft --bench`. While playing, `F3` shows the pictures a second and the slowest of the last three seconds.

A mode that could leave a black screen, or move the picture to another screen, asks "Keep this?" and goes back by itself after ten seconds. Until then the old one stays in the file, so a crash or a power cut can't leave you with it. If the saved screen or mode is gone at the next start, the nearest thing there is gets used and the wish stays in the file.

`scale` is how finely the world is drawn against the window; the interface is always sharp. Above 100% it stops at 16.6 million pixels, about 900 MB of surfaces by estimate. `auto` is on until you choose a size yourself: it starts from a guess by the graphics chip's name and the number of pixels, comes down within half a second when the chip can't hold the screen's rate, and goes up only when the next size should still fit. On a screen of 120 or more it takes an even part of the rate, never under 55, if the whole would look blurred. After fifteen quiet seconds it notes the size in `pace`, where the next start begins. `gfx scale`, `display scale 100` and the preset `ultra` count as choosing.

How long the chip took is asked of the chip itself. Apple's OpenGL has no clock worth trusting, so on a Mac one frame is timed by waiting for it, only when frames come late or before a finer size is tried; `BLOODCRAFT_CLOCK=0` does the same anywhere. Where that says nothing either, as on an iPhone, it tries a step up after five seconds on time, and waits longer after each try that fails. It never aims for more than `limit` or the screen allow; set `auto` and `limit` to the same number and they move together.

Sizes are real pixels, also on a screen the desktop enlarges.

## Controller

The picture at the top shows what the controller says right now, and beside it where the dead middle of each stick ends and where a trigger begins to count. So a stick that drifts is seen at once, and the slider that cures it is on the same page.

Giving a button something that another one had makes the two change places, and the page says so. It also says when something one can't play without, such as jumping, is on no button any more. "As it says" draws the buttons of the brand the controller reports; most copies report an Xbox one.

## What a machine without a screen can't check

Tests cover reading screens and modes, choosing the nearest, the question and its countdown, the limits, the automatic scale and what is written down. In a test the window is hidden and never fills a screen. So these need a person at a monitor: real mode switching, more than one screen, borderless and full on X11 and on Wayland (where the desktop may refuse a mode or a place), adaptive V-sync, screens the desktop enlarges, sound moving between devices, and how a real controller feels in the hand: its rumble, its drift and its triggers.

## Adding one

A field in `Settings` with a line in `lines` and one in `take` (game/prefs.blood), or a command that keeps its own file. Then a control on the page: game/settings_screen.blood, display_screen.blood, sound_screen.blood or appearance.blood. Push the command to `set.dress.asks`. After adding a shader file, run `tools/shader_pictures.sh NAME`.
