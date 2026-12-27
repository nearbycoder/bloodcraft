# Network

The server runs inside `Hall`; everyone else talks to it in frames (`wire.blood`). `core/` moves bytes only, so tests run both ends in one process. Sockets are in `game/native/net.c`.

## Hosting, while a world runs

    hall.hosting() -> Option<u32>          the port, or .None while closed
    hall.host(port) -> Result<u32, str>    opens, or moves to another port; whoever is here stays
    hall.host_at("127.0.0.1", 0)           reachable only through a tunnel on this machine, any free port
    hall.unhost()                          closes, telling guests why
    hall.invitation(), my_addresses()      what to give a friend
    hall.s.lock(word)  lock("")            sets, changes or removes the password;  hall.s.locked()
    hall.s.call_me(name) -> str            gives whoever plays at this machine another name, at once; answers the one they got
    hall.s.guests() -> Vec<core.Guest>     id, name, op, host, agent, ping, from
    hall.out.relay_rate = 200000           bytes a second shared by everyone on a relay; 200000 unless changed

The same as commands: `host on [PORT]`, `host off`, `port N`, `password WORD|off`, `address`, `players`, `kick`, `ban`, `unban`, `bans`, `invite NAME|only|everyone`. Bans, invitations and operators go by key, never by name. Guests by invite code ([ONLINE.md](ONLINE.md)), and any arriving from this machine's own address, count as tunnelled (`core.relayed`): they are always remote, are banned by key alone, and share one count of wrong passwords.

## Joining, apart from what is being played

    let j = Join.start(parse_place(text), me, password)    Place is .At(host, port) or .Code(invite)
    j.poll(dt) -> Joining      once a frame: Finding, Dialling, Knocking, Settling, Ready, Refused(why)
    j.progress()               in words, for a screen; an invite code takes a few seconds
    j.greeting()               title, creative, locked, players, most
    let (c, line) = j.take()   once Ready; line.leave(mut old, mut hall) first
    j.cancel()

`core.Refusal` says why not (`PasswordNeeded`, `Full`, `Banned` ...) and `.text()` puts it in words. `enter(mut hall, me)` steps into this process's own world. `Ear` lists worlds heard on the local network.

## A look without joining

For a list of servers, `game/peek.blood`:

    let k = Peek.at(parse_place(text))      then k.poll(dt) once a frame while k.state == .Asking
    k.state                                 Here, Foreign (another version), Away
    k.said, k.ms                            title, creative, locked, players, most; and the delay

It connects, hears the greeting and leaves. The Servers page does so every 8 seconds while it is open (`game/scouts.blood`), and never touches `known_servers`. The server spends one greeting of about 80 bytes on it, over TCP, so it can't be aimed at anyone else.

A player who never chose a name is asked for one the first time others will see it: before the first join, and before a world of theirs opens to friends (`game/naming.blood`). The name offered is made up, and never comes from the computer. Whoever comes back under another name keeps their animals and what plugins noted about them (`core/renamed.blood`).

## Who may do what

`core/roles.blood`. Roles are guest, operator, admin and owner, kept by key and saved with the world. Every check asks one function, at the moment it matters:

    s.may(id, .World) -> bool        Look World Moderate Appoint Extend Companions Host Screen
    s.role(id) -> core.Rank          c.role, c.roles[id] on a client, for menus only
    power_of(words) -> Power         what a command needs; name a new one here if it isn't .World
    s.plugin_command(line)           a plugin's voice: changes the world, never people's roles or hosting
    s.offer_claim() -> Option<str>   a one-time code for a server nobody owns; print it, never keep it

Commands: `role NAME [ROLE]`, `roles`, `op`, `deop`, `claim CODE`. Nobody gives a role as high as their own or acts on someone as high as they are; the machine's own console stands above owners. `as NAME COMMAND` borrows a place in the world, never rights. A new power is a line in `Power` and one in `needs_role`, not a check of its own.

## Tools over the game connection

`core/asking.blood`. Any client may send a command, or an operator a tool call, and get the whole answer back, apart from chat:

    let id = c.request("query world")        a command
    let id = c.request_tool(json)            a tool call: any text, usually JSON
    c.answer_to(id) -> Option<Answer>        id, ok, text, once all of it is here
    c.answer_progress(id), c.drop_ask(id)

    for q in std.mem.take(mut s.calls) {     on the server, in the program around it
        if !s.may(q.id, .Extend) { s.reply(q.id, q.ask, false, "error: ..") } else { .. s.reply(q.id, q.ask, true, text) }
    }

| Frame | Kind | Body |
| --- | --- | --- |
| ASK, client | 15 | id u32, flags u8 (1 first, 2 last), if first: kind u8 (0 command, 1 tool), mark u64, seconds since it was first asked u32; bytes |
| DROP_ASK, client | 16 | id u32 |
| ANSWER, server | 150 | id u32, flags u8 (1 first, 2 last, 4 failed), length u32 if first, bytes |

Every frame is a u32 length, the kind, then the body, little end first. The client picks ids and must not reuse one that is open. Questions are up to 256 KB, answers 1 MB, 8 open at once and 10 a second after a burst of 20; past that the answer is a failure saying so. Pieces are 4 KB and wait while game traffic does, so a long answer runs at up to 240 KB/s on a good link and pauses on a bad one.

A line may drop before the answer comes. The next session takes the open questions over (`Client.resume`, `core/kept.blood`) and asks them again under the same mark. The server knows a mark it has seen from that player: it carries nothing out twice, and sends the answer it had, or the one still to come. Answers are kept five minutes, 32 to a player. A server that started in between says that it doesn't know. A question that arrives together with the end of its line is still carried out, so work for the program around the server (`Errand`) names who asked in `by`; don't look them up by connection, they may be gone. Compare players by the part after the `#` (`same_person`), never by name: a name may be taken when its owner comes back. Files on their way (bundles) are not taken over.

## What keeps this honest

A player proves they hold their key by signing the server's one-time number, and proves they know the password without sending it. The right to do things then belongs to the connection, so privileged frames carry no signature of their own. That is only as good as the connection:

- `core/veil.blood` encrypts and numbers every frame, and both proofs cover the one connection they were made on. So nobody on the path can read or change anything, and a dishonest server can't pass a signature on to another server. `game/sealed.blood` puts it on the sockets; a connection inside this process has none.
- What remains is the first visit: nothing says the server's key is the right one, so someone in the middle that first time stays in the middle. A claim code typed on such a visit is theirs too. After that the key is in `known_servers` and a different one is refused.
- An invite code names the machine, so its link doesn't have that gap.

[SECURITY.md](SECURITY.md) has the rest.

## On a real link

`core/hunch.blood` shows digging, placing and satchel clicks at once and settles them when the server has seen the step they belong to. `core/scene.blood` sends what moved since each client was last told, far things less often; `lean.blood` does the same for frames sent over and over, and `squeeze.blood` compresses what is left when it is over 400 bytes. `core/ground.blood` makes four chunks a step for everyone in turn, and changes to blocks go only to clients that hold the chunk. When more than 24 KB is waiting for a line, only blocks and words are sent until it catches up.

A strike is judged against the picture it was aimed at, at most 0.3 seconds old (`rewind.blood`). A line that stalls may catch up half a second of steps; what would leave the player living in the past is dropped.

A program that is held up (a slow disk, a machine with too much to do) still says it is there: a small thread (`native/steady.c`) sends a beat, two bytes of 255, after each second without a word, for up to thirty seconds, or five minutes while the first picture of a world is still to come, since a machine without a graphics chip may need that long for it. It may do so only between whole sealed records, so whatever writes to a line calls `Net.rest(f)` once everything it had is sealed and sent. Beats are not sealed themselves: `Veil.take` counts them as a sign of life and nothing more, so somebody in between can add some and gain nothing. A server believes them only of players who are in. The player sees "Waiting for" the server after a while instead of losing it. Joining (`Join` in `game/line.blood`) goes by the same: a host that has greeted a guest and then stands still over its first picture is waited for as long as its beats come, up to five minutes, and one that hasn't said a word yet for thirty seconds. If it was the guest's own game that stood still for over four seconds, and the server took it for a stranger who only holds a place, it knocks once more, up to five times.

When nothing at all has come down the line for eight seconds, or it breaks, `game/again.blood` knocks again with growing pauses while the old picture stays on screen, and swaps the new session in when it is ready. The server keeps the player's place and things. An answer (kicked, banned, wrong password, closed) ends it at once; after nine tries it waits for Enter. Whoever takes the player to another machine sets `again = Again.to(place, password)` along with the new line; `again.stop()` when they come home.

## Talking, and ground of one's own

`core/chat.blood`: `say`, `msg NAME TEXT`, `r TEXT`. Names wear a color made from the player's key (`c.tints`), which chat, name tags and the Tab list share. Private words go to two people and never to plugins. Six lines in a breath, then one every second and a half.

`core/plots.blood`: `plot add NAME [RADIUS]` claims a square of ground from bottom to sky; `trust`, `give`, `remove`. The rules `plots`, `plot_size` and `guests_build` limit guests; operators may change anything anywhere. The check is in `World.write`, through `World.fence`, which is set for as long as a player's turn lasts, so a new tool or block needs no check of its own. What must stop *before* something is dropped or used up asks `g.barred(input)` or `g.w.fence.bars(x, z)`. Anything that changes the world outside a player's turn (a blast, a flame, a flood) should ask `g.warded(x, z)`. Commands and plugins are not fenced. Loose vehicles and creatures in a plot can still be harmed, except that a vehicle standing there can't be hit or opened by others. Arms, pipes and belts just outside still reach one block in, so keep stores off the edge.

## Try it

`--netbench` measures 32 players with 200 creatures; `core/netsim.blood` is the same in tests. `bloodcraft --bot 8 --join 127.0.0.1` sends eight wandering players with no window into a real server and prints how they fare every five seconds; `tools/crowd.py` starts the server too and says what it cost.

People in a crowd are told of each other in turns (`thin` in `core/scene.blood`; the client works out the same, to know how long a glide takes). A line on a relay gets a share of what the relay carries, and `Server.hold_back` leaves out what will be said again anyway once a fifth of a second's worth waits for it. A server with no time for everything does without far creatures first and slows the world last (`core/thrift.blood`); the steps people took are always carried out, also those from while it stood still (`Server.owe`).

`tools/x net` plays all of this over real sockets on 127.0.0.1 and counts what is left open.
