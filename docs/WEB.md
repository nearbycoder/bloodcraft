# The game in a browser

It is at [bloodcraft.app/play](https://bloodcraft.app/play/), from the newest release that has it. It is the whole game, not a second one: the same Blood and the same C, linked by Emscripten.

```sh
tools/web build        # the page, in .build/web/site/play; the first time it also fetches Emscripten (1.4 GB) and builds SDL
tools/web try          # http://127.0.0.1:8018/play/
tools/web check        # plays it in a hidden Chrome and a hidden Firefox, about a minute
```

`?options=--world+attic` in the address passes options, as on a command line.

## How it is built

`tools/web` has Blood translate `web/` for `wasm32-unknown-unknown`. Blood hands each of its files to a C compiler and the whole to a linker; `tools/web` stands in for both, sends Blood's files to Emscripten's clang and ours to `emcc`, and lets `emcc` link. Blood brings a small C library of its own for pages that have none; `fit` in `tools/web` takes it out where Emscripten has the same. Blood's std has no clock on wasm and asks for threads in three places, so it is built once with `web/blood.patch`.

Two programs come out of the same files: `game.wasm`, and `hand.wasm` with only what its workers need.

## What is different there

| | |
| --- | --- |
| Drawing | WebGL 2, by the ways phones without extensions draw (`game/native/es.c`). In C, `WEB` is 1 and so is `PHONE` |
| The main loop | Emscripten's Asyncify leaves the game in `hs_swap` and comes back with the browser's next picture. Only the functions named in `WAITS` in `tools/web` can be left; anything else that waits would break it |
| Threads | None: Blood's runtime has none on wasm, so shared memory would not be safe. Land and meshes are made by plain workers that get letters: `core/courier.blood`, `web/hand.blood`, `game/native/letters.c`, `web/page/worker.js`. That also spares the headers shared memory needs, which GitHub Pages can't send |
| Recordings | Read by one more worker (`Reader` in `game/reels.blood`), which gets each file whole with the order |
| Plants, vines, flames and signs drawn in memory | By the same worker (`draw_letter` in `game/easel.blood`); until one is back its block wears plain colors, as on computers |
| Smaller copies of block pictures | By the chip, as elsewhere. WebGL only draws into them when the texture's room is fixed (`array_of` in `game/native/art.c`); `tools/web check` fails when `painting` reports a long way round |
| Licences | `tools/web build` writes the texts of all that is compiled in to `play/licences.txt`, and the page links to it while it is covered |
| Music | 33 MB, so it isn't in the pack: `Win.bring` fetches a piece when it is first wanted, and plays written music if it takes longer than four seconds |
| A world as a file | On the page of worlds: "Save as a file" hands out the save itself, `NAME.blood-world`, which the game on a computer takes up from its `worlds/`, whatever a browser called it (`take_up`). "Open a file", or dropping it on the page, brings one in: it is read whole first and refused if it can't be. What the map showed is not in the file, so that starts anew |
| Files | Emscripten's folder in memory, through `web/files.blood` and `web/native/files.c`. `web/page/store.js` copies what changed to the browser's storage (IndexedDB), a second after it was written, all or nothing, and puts it back at the next start. It notices every change by itself, whoever writes (`watch`), and the page says so if the browser has no room. Clearing the data of the site removes it. A browser keeps them apart by address, port included |
| Two tabs | The second one says that the game is open already: both would write over the same worlds |
| A tab at the back | `hw_wait_picture` tells the game what a phone would (`game/native/life.c`): it saves at once and stops drawing |
| The mouse | Escape gives it back without the page hearing of the key, so `hs_pump` takes the loss of it for Escape and the game rests |
| The graphics chip forgets everything | The world is saved and the page starts itself again, with "Continue" in front |
| How finely it draws | Chrome has a clock for the chip (`hg_chip_start` in `game/native/gfx.c`). Firefox and Safari have none, and there it goes by frames that come late |
| Drawn by the processor | 2 to 3 seconds a picture. The page says so and leaves the choice |
| Plugins | None, not even those that come along. A plugin is a library loaded while the game runs, on a stack of its own that is set aside whenever it asks something (`game/native/plug.c`). WebAssembly has neither; it would take each plugin linked in and Asyncify over all of them |
| Menus | `u.web` leaves out what can't work: servers, friends, plugins, the companion, texture packs, quitting. The page "The full game" says so once. `BLOODCRAFT_WEB=1` shows a computer the same menus |

A change to a chore or to what is made of it (`core/crew.blood`) has to cross in a letter too. The test "a crew that can only be written to builds the same" compares land and meshes.

## Playing with others, later

A browser opens no TCP connection of its own choosing, only WebSockets, so today's servers can't be reached from the page. What it would take:

1. **On the server, a second way in on the same port.** A browser's first bytes are `GET `, a game's never are. The server would answer the WebSocket greeting (SHA-1 and base64), then unpack frames, whose contents from a browser are masked, and hand on what is inside. In there everything stays as it is: the same encryption, keys, passwords and messages. In C beside `game/native/net.c` or in Blood behind `Net`; `hn_read` and `hn_write` hide it from the rest. The limits on size and pace have to hold for the unpacked bytes too, and each half-finished greeting has to cost as little as it does now.
2. **In the page, `hn_dial`, `hn_read` and `hn_write` over a WebSocket.** The game reads without waiting already, so this is the small part.
3. **A certificate.** The hard part. A page from https may only open `wss://`, and that needs a name and a certificate a browser trusts. A server on the internet can have both, most simply from a proxy such as Caddy in front of it. A friend's computer on the home network can't, so those games stay closed to browsers. Whether the relays behind invite codes can carry a browser's connection has not been tried.
4. **Care about who asks.** Any website can open a WebSocket to a server its visitor can reach. The server's own keys and password still stand in between, but it should take only pages of `bloodcraft.app` and those named in `server.conf`.

## Checking

`tools/web_test.mjs` has the parts. `visits` lays `tests/web/first_visit.play` into the page's storage and lets the game play it, then starts the browser anew and looks for what was left. `hands` uses real clicks and keys. `feel` walks by finger and by a made-up controller and turns the page, in Chrome only. `without` takes things away. With `SOFT=1` everything is drawn by the processor, and only `starts` and `without` make sense.

A play script here needs `--shown`: a hidden game never shows a picture, so the browser never gets its turn and no worker is heard.

Firefox draws only on a display, so it gets one of its own from `kwin_wayland --virtual`, which nobody sees. That display has no pointer, so whether Firefox holds the mouse can't be tried there.
