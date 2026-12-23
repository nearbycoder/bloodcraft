# Settings

Everything is in the main menu and in the pause menu, by mouse and by keyboard, and most of it is also a command: type it in the console, or `bcraft display ...` from a terminal. A page asks for the same command, so the two can't disagree.

| Page | What | Command | Kept in |
| --- | --- | --- | --- |
| Play | name, mouse, walking sway | | `settings` |
| Comfort | shaking, lightning, particles, hand sway, heat haze | `feel NAME 0..1.5` | `feel.txt` |
| Display | window, screen, resolution, refresh rate, render scale, V-sync, limits | `display ...` | `display` |
| Picture | appearance, field of view, distance, interface size, detail | `appearance ...`, `gfx ...`, `art N` | `settings`, `gfx.txt` |
| Shaders | a picture of each file in `shaders/`, and its knobs | `shader ...` | `shader.txt` |
| Sound | volumes, what plays now, how often and which music, speakers, silence behind other windows | `volume ...`, `music ...`, `sound device ...` | `volume`, `settings` |
| Keys | every key | | `settings` |

## Display

    display                             what is on, and what every screen offers
    display mode window|borderless|full
    display screen 2                    or its name
    display size 1920x1080@60           of the window; of the screen itself when full
    display scale 40..200 | auto [FPS]
    display sync off|on|adaptive
    display limit 30..1000|off          display away 5..1000|off     the same behind another window
    display keep | back

A mode that could leave a black screen, or move the picture to another screen, asks "Keep this?" and goes back by itself after ten seconds. Until then the old one stays in the file, so a crash or a power cut can't leave you with it. If the saved screen or mode is gone at the next start, the nearest thing there is gets used and the wish stays in the file.

`scale` is how finely the world is drawn against the window; the interface is always sharp. Above 100% it stops at 16.6 million pixels, about 900 MB of surfaces by estimate. `auto` goes by the graphics card's own time, down after 0.4 s of being late and up only when the next step should still fit.

Sizes are real pixels, also on a screen the desktop enlarges.

## What a machine without a screen can't check

Tests cover reading screens and modes, choosing the nearest, the question and its countdown, the limits, the automatic scale and what is written down. In a test the window is hidden and never fills a screen. So these need a person at a monitor: real mode switching, more than one screen, borderless and full on X11 and on Wayland (where the desktop may refuse a mode or a place), adaptive V-sync, screens the desktop enlarges, and sound moving between devices.

## Adding one

A field in `Settings` with a line in `lines` and one in `take` (game/prefs.blood), or a command that keeps its own file. Then a control on the page: game/settings_screen.blood, display_screen.blood, sound_screen.blood or appearance.blood. Push the command to `set.dress.asks`. After adding a shader file, run `tools/shader_pictures.sh NAME`.
