# Touch

Bloodcraft is played with fingers on phones and tablets, and on a computer whose screen can be touched. Fingers, keys, mouse and controller all work at any time, and pages name the buttons of whichever was used last. While a controller is connected the buttons for fingers are not on the screen at all: see [With a controller](#with-a-controller).

## Playing

| Fingers | What they do |
| --- | --- |
| slide the left thumb | walk. The stick comes to wherever the thumb lands; a small push walks slowly, its rim sprints |
| slide anywhere else | look about |
| tap | place, open, eat, or strike a foe, right where you tap, on the walking side as well |
| rest a finger | break what is under it, with a ring around the finger to show how far along it is; slide on to the next block without lifting |
| rest, with a bow in hand | draw; look with the same finger, and lift to let go |
| the belt | tap or slide to choose, rest on something to drop one |
| the round map | tap for the whole one |
| the goal card | tap for the journal |

The round buttons are jump, sneak (sinks in water, comes down when flying), menu, talk and satchel. Strike, guard and dodge appear while something is held that can do it, or while riding. In a creative world, tap jump twice to fly.

With a bow, with something to throw, and while riding, you aim with the middle of the view. Settings, Touch can make it so for everything.

## Pages

A tap presses, a slide scrolls, two fingers pull the map closer. Resting a finger on a thing tells you about it. A tap beside something small still finds it. The cross in a corner leaves a page, whatever is open on it.

On a phone or tablet a line to write in brings up the system's own keyboard, and the page moves so that the line stays in view. On a computer's touchscreen the game's own keyboard comes up from below; it goes away as soon as a real key is pressed.

The button with the little keyboard opens the line for talking, and beside it *Companions*.

In the satchel, tap a stack and then a place, or drag it there. Three buttons say what a tap does: *Take all*, *Take half*, or *To belt* (*Send over* beside an open chest). With a stack in hand they are *Put all*, *Put one* and *Drop*.

## With a controller

As soon as a controller with two sticks is connected, and from the start when it was there already, the walking stick and all round buttons leave the screen. The belt, the goal and the map take the places they have on a computer, and what is named to press is the controller's. No tap brings the buttons for fingers back.

Fingers go on working on every page: menus, the satchel, chests and the map, and a tap on a line to write in brings up the phone's own keyboard. The cross in the corner comes with the first tap. In the world a slide turns the view and a finger does nothing else, so a hand that holds the screen breaks nothing.

When the controller is switched off, falls asleep or goes out of reach while it is being played with, nothing it held stays held and the buttons for fingers are back at once. A world of your own waits on the pause screen until you go on; a world others are in goes on without waiting, as it does whenever you pause.

A remote or another thing with buttons and no sticks can be used on pages, but it takes no buttons off the screen. All this is the same on a computer with a touchscreen; keyboard and mouse work as they always do.

## Screens

A phone is played lying on its side. A screen whose shorter side is 600 points or more, such as a tablet or an unfolded phone, is played either way up. There the belt stands four over four in the corner of the thumb that looks, since the middle is out of reach. Folding or unfolding changes over at once and lets go of whatever was held; each of the two keeps its own places for the buttons.

Beside another app, on half the screen or in a small window, nobody has to turn anything: a tall window is played like an unfolded phone, a low one with the buttons above the belt. Pages then show one thing at a time, and a row of tabs that is too long slides along as you choose.

Settings, Touch: where you aim, how far a swipe turns, how large and how clear the buttons are, everything mirrored for the left hand, and small knocks under the finger. *Move the buttons* lets you drag each to where your thumb wants it, make it larger or smaller, or put it away, and bring out others: camera, picture and command line.

A pen is one more finger on a phone or tablet, and a mouse on a computer.

## How it works

| File | What it does |
| --- | --- |
| `game/native/touch.c` | what SDL says about fingers, density, edges and the system's keyboard |
| `game/gestures.blood` | follows each finger from landing to lifting |
| `game/touch.blood` | playing: whose a finger is, and which deeds ([INPUT.md](INPUT.md)) it does |
| `game/touch_page.blood` | pages: makes a pointer of a finger, by what the page says can be hit |
| `game/slate.blood` | how large the interface is on a screen, and whether it is open |
| `game/touch_draw.blood`, `touch_words.blood`, `touch_screen.blood` | buttons; words for fingers, first lessons; the settings page |

Lengths for fingers are points, 160 to an inch: `u.pt` pixels each. A target is 44 of them. A control made with the kit in `widgets.blood` needs nothing more; a page that tests the pointer itself calls `u.catch(x, y, w, h, .Tap)` for what can be hit, moves by `u.pan`, and puts its rows `u.line(34.0)` apart.

A computer can stand in for a phone, without a window only:

    .build/bloodcraft --shot page.png --size 2448,1848 --touch 2.625          pixels to a point
    tools/play.py FILE --size 2340,1080 --touch 2.75,80,0,0,0                 and what the edges take: left, top, right, bottom

A page is laid out for `u.phone`, which stays the same as long as the game runs, so nothing jumps when a controller and a finger take turns. What only words and buttons depend on goes by `u.touched`: whether fingers were used last. What lies over the world while playing goes by `u.thumbs`, which is never set while a controller is connected. Sentences that name a key or a mouse button go through `u.told_as`.

`HANDS=touch tests/play/menus.py` goes through every menu by fingers alone on a computer's touchscreen, `HANDS=phone` on a phone with its own keyboard, and `HANDS=padphone` by controller alone on a phone. Its parts `cover`, `inner` and `long` take a picture of every page on a folded, an unfolded and a long phone.

The steps for fingers in a play are at the top of [script_touch.blood](../game/script_touch.blood). `expect big` fails when something on the page is too small for a fingertip.
