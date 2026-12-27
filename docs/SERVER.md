# A server of your own

`bloodcraft-server` keeps a world open whether or not anyone is playing. It needs no screen, sound or graphics, and runs on any 64-bit PC (x86-64) with Linux from about 2019 on, such as Debian 10 or Ubuntu 20.04, and on 64-bit ARM machines from about 2020 on, such as Debian 11. An empty server uses about 20 MB of memory and next to no processor time.

- [Start in a minute](#start-in-a-minute)
- [What size of machine](#what-size-of-machine)
- [A rented Linux machine](#a-rented-linux-machine)
- [A machine at home](#a-machine-at-home)
- [Docker](#docker)
- [Settings](#settings)
- [Who owns it, and who may join](#who-owns-it-and-who-may-join)
- [Privacy on the way](#privacy-on-the-way)
- [Running it](#running-it)
- [Backups](#backups)
- [Moving a world](#moving-a-world)
- [Updating](#updating)
- [Plugins](#plugins)
- [An AI companion on the server](#an-ai-companion-on-the-server)
- [When something is wrong](#when-something-is-wrong)

## Start in a minute

Download `Bloodcraft-server-linux-x86_64.tar.gz`, or `Bloodcraft-server-linux-arm64.tar.gz` for an ARM machine, from the [releases](https://github.com/nearbycoder/bloodcraft/releases) (from v0.2.0 on). Take the same version as your game. Then:

    tar -xzf Bloodcraft-server-linux-*.tar.gz
    cd bloodcraft-server-*/
    ./bloodcraft-server

It makes a settings file (`server.conf`) and a world, then prints the addresses to join with and a code. In the game, join that address and type `/claim CODE`: the world is now yours. Type `stop` to save and stop.

The download has no compiler. The plugins that come with it run, but new or changed ones can't be built there; [Plugins](#plugins) says how to add that. `tools/package-server` makes the same package from the source.

**Choose the mode first.** A world is survival or creative for good. For a creative one, start it the first time with `./bloodcraft-server --mode creative`.

## What size of machine

One ordinary core and 1 GB of memory is plenty for a group of friends. The game itself runs on one core, so a fast core helps more than many of them.

**To plan for** (estimated, for rented cores about a third as fast as the one measured below, with room to spare):

| Players at once | Cores | Memory | Upload |
| --- | --- | --- | --- |
| up to 8 | 1 | 512 MB | 1 Mbit/s |
| up to 16 | 1 | 1 GB | 2 Mbit/s |
| up to 32 | 1, or 2 with an invite code | 1 GB | 4 Mbit/s |
| up to 64 | 2, or 3 with an invite code | 1 GB | 10 Mbit/s |
| 100 and more | 2, better joined by address than by code | 2 GB | 20 Mbit/s |

`max_players` is 16 unless you change it. Compiling plugins on the server needs up to 2 GB more while it lasts (`compile_memory_mb`).

**Measured** with bots that walk, dig and build, on one core of a fast desktop processor (Ryzen AI Max+ 395) that had plenty else to do. The left column is the highest of three runs of 15 seconds. The rest are single runs of 20 seconds, so take them as rough:

| Players | Close together: core, sending | Far apart or flying into new land: core, memory |
| --- | --- | --- |
| 8 | 3%, 30 KB/s | 12%, 283 MB |
| 16 | 5%, 79 KB/s | 19%, 221 MB |
| 32 | 7%, 209 KB/s | 16%, 329 MB |
| 64 | 11%, 576 KB/s | 20%, 390 MB |
| 100 | not measured | 33%, 326 MB, 816 KB/s |
| 128 | 27%, 1520 KB/s | not measured |

- **The network adds to what is sent**: about 2 KB/s for each player, by estimate. The upload in the first table has room for it.
- **Memory follows the land in use**, not the players: about 34 MB, and 128 KB for each piece of land that is loaded. People close together share theirs, so 128 of them took 47 MB in all. It never needs more than about 1 GB (worked out, not reached). Two runs of 25 minutes with 12 and 24 players didn't grow.
- **Creatures and machines**: 32 players with 200 creatures, 8 yards of machines, trains, crops and running liquid took 12% of a core.
- **Saving** doesn't stop the game. With 16 players in a world with 3.4 million changed blocks, the longest step was 7 ms, of the 16.7 there are.
- **A slow machine**: held to a third of that core, a server with 32 players, 182 creatures and 4 such yards kept up, and nobody was pulled back. Held to 8%, one with 64 players and 175 creatures stood still for 8 seconds in all, and at 4% it was plainly too little.
- **Flying at full sprint** (250 blocks a second) costs little, since each flier's own game steers them and the server only checks it, by the land it has: 4% of a core for 16 people at once and 5% for 32, with 86 and 84 MB (the middle of three runs of 15 seconds). Nobody among the 16 was pulled back, and one of the 32 was, once, just after joining.

**By invite code** the helper that carries the connection works harder than the game does. With everyone connected directly it took 10% of a core and 56 MB for 8 guests, 16% and 75 MB for 16, 41% and 102 MB for 32, and 72% and 111 MB for 64, on the same machine, with nothing going over the internet. It runs beside the server, so give it a core of its own from about 32 guests. Guests who can't be reached directly share a relay, and `far rate` (200 KB/s) is for all of those together: about 24 in one crowd, or 60 spread over the land, by a simulation of such a relay. With more, everyone on the relay hears less often about the others. docs/ONLINE.md has more.

**To see how yours is doing**, type `pace`, or `./bcraft pace`:

    keeping up: yes
    step: 0.37 ms on average, 1.60 in 99 of 100, 6.84 at most, of 16.7 (the last minute)

A step is a sixtieth of a second of the world, so it must take less than 16.7 ms. `work` is the part the server spent computing; if the step is much longer than that, other programs on the machine are in its way. `pace new` starts counting afresh.

When there isn't time for everything, people come first. Creatures far from everyone move less often and no new ones turn up, then less land is kept around each player, and at last the world runs slower than the clock. It all comes back by itself. `pace` says when this happens.

## A rented Linux machine

Copy the download there, then install it with a user of its own. Nothing here is specific to one company.

    sudo tar -xzf Bloodcraft-server-linux-*.tar.gz -C /opt && sudo mv /opt/bloodcraft-server-*/ /opt/bloodcraft
    sudo useradd --system --home-dir /var/lib/bloodcraft --shell /usr/sbin/nologin bloodcraft
    sudo cp /opt/bloodcraft/bloodcraft-server.service /etc/systemd/system/
    sudo systemctl enable --now bloodcraft-server

To choose anything before the first start, such as the mode or a password, put it in `/etc/bloodcraft.env` before the last command:

    BLOODCRAFT_MODE=creative
    BLOODCRAFT_PASSWORD=something long

    sudo chmod 600 /etc/bloodcraft.env

Then see how to join, and ask for your claim code:

    sudo journalctl -u bloodcraft-server -e
    sudo -u bloodcraft env BLOODCRAFT_HOME=/var/lib/bloodcraft /opt/bloodcraft/bcraft claim

Let players in through the firewall: TCP port 25077. With `ufw` that is `sudo ufw allow 25077/tcp`. Most hosts also have a firewall on their website; open the same port there.

Settings, worlds and backups are in `/var/lib/bloodcraft`. After editing `server.conf` there, `sudo systemctl reload bloodcraft-server`. The unit starts the server again after a crash or a reboot, and lets it write to that folder only.

## A machine at home

Start it as in the first section, or with the same systemd unit. Players on your own network join with the address it prints. Set `lan = yes` and their games find it by themselves.

Friends elsewhere can't reach a machine behind a home router until you give them a way:

- **An invite code**, the easiest. Set `invite_code = yes`, or start with `--invite-code yes`. `./bcraft far code` shows the code; friends paste it where an address would go. Nothing is opened on the router and everything is encrypted. The code stays the same after restarts, so friends save it once. `far new` replaces it if it gets out. Its key is `far/NAME.key`: take `far/` along when the server moves, and give it to nobody. With `bind = 127.0.0.1` the code is the only way in. docs/ONLINE.md says what the relays in between can see.
- **A private network** such as WireGuard or Tailscale, with you and your friends on it. Nothing is open to the internet, and everything is encrypted. Set `bind` to the machine's address on that network to accept nobody else.
- **Port forwarding.** In the router's settings, forward TCP port 25077 to this machine, and give friends your public address. Set a password first: strangers do scan for open ports. Some providers share one public address between homes, and then this can't work.

## Docker

The package has a `Dockerfile` and a `compose.yaml`. In its folder:

    docker compose up -d
    docker compose logs                              how to join
    docker compose exec bloodcraft bcraft claim      the code that makes you the owner
    docker compose exec bloodcraft bcraft players

The container runs as a user without rights, on a read-only disk, and keeps everything in the volume `world`. Settings go under `environment:` in `compose.yaml`, or in `/data/server.conf` inside the volume. For a password, mount a file and set `BLOODCRAFT_PASSWORD_FILE` to its path.

The mode counts from the first start, so uncomment `BLOODCRAFT_MODE` before it if you want a creative world.

| Image | Size | Plugins |
| --- | --- | --- |
| `slim` | 160 MB | Runs those that are already built, including the ones that come along. Can't compile a new or changed one. |
| `full` | 970 MB | Also compiles them, live. Make the package with `tools/package-server --toolchain`, and set `target: full`. |

Without compose:

    docker build --target slim -t bloodcraft-server:slim .
    docker run -d --name bloodcraft -p 25077:25077 -v bloodcraft:/data --read-only --tmpfs /tmp \
      --cap-drop ALL --security-opt no-new-privileges bloodcraft-server:slim

## Settings

`server.conf` explains each one, and `./bloodcraft-server --settings` prints them all. The same setting can come from three places; the later one wins:

1. `server.conf`: `max_players = 8`
2. the environment: `BLOODCRAFT_MAX_PLAYERS=8`
3. a flag: `--max-players 8`

`./bloodcraft-server --check` says whether they are right and changes nothing. After an edit, type `config reload` in the console (or send SIGHUP). Settings marked `(restart)` in the file wait for a restart, and it tells you which. A mistake in the file changes nothing in a running server.

Passwords and keys are never accepted as flags, because everyone on a machine can read those. Use `password_file`, `BLOODCRAFT_PASSWORD`, or the file itself with `chmod 600 server.conf`.

`world`, `mode` and `seed` say which world to open or make. A name that isn't in `worlds/` yet makes a new world. `seed` is a number or words, and the same ones give the same land in the game. The server refuses to start when `mode` or `seed` contradict a world that exists.

**Several servers on one machine:** a folder and a port each.

    ./bloodcraft-server --home ~/worlds/north --port 25077
    ./bloodcraft-server --home ~/worlds/south --port 25078

## Who owns it, and who may join

While nobody owns the world, each start in a terminal prints a code that works once, for an hour. Whoever types `/claim CODE` in the game becomes the owner. `claim` in the console, or `bcraft claim`, makes a new code. When there is no terminal, as under systemd or Docker, the code is never printed, since that output is a log. The owner appoints others with `/role NAME admin` or `/op NAME`; docs/NETWORK.md lists the roles.

| To let in | Do this |
| --- | --- |
| anyone who knows a password | set `password_file` or `BLOODCRAFT_PASSWORD` |
| only certain people | `who = invited`, then `invite NAME` |
| everyone but one | `ban NAME` |

Bans, invitations and roles belong to a player's key, not their name, so nobody gets in by taking a friend's name. The server warns at the start when it can be reached from everywhere and has neither a password nor a list. Take that seriously on a rented machine.

## Privacy on the way

Everything between a player and the server is encrypted, and a password is never sent, only proof of knowing it. The server has a key of its own in `server.key`. A game remembers it from the first visit and refuses to join if another key answers there later.

What is left is that first visit: someone in between at that moment could pose as the server, and take a claim code or an admin's commands. So compare keys once. `host key` in the server's console prints its key, and the player's `known_servers` file has the one their game met. Or come in the first time through something that already knows the right machine:

- **An invite code** (`invite_code = yes`). It works on a rented machine just as well as at home.
- **A private network** (WireGuard, Tailscale), as above.
- **SSH**, if you have an account on the machine: `ssh -L 25077:127.0.0.1:25077 you@machine`, then join `127.0.0.1`.

For administration, `bcraft` on the machine itself over SSH never touches the game's network.

## Running it

Type commands into the console, or send them from another terminal with `bcraft`, which talks to the server through `server.sock` in its folder. Only the server's own user can.

    ./bcraft players
    ./bcraft say Back in five minutes
    ./bcraft help

Under systemd:

    sudo -u bloodcraft env BLOODCRAFT_HOME=/var/lib/bloodcraft /opt/bloodcraft/bcraft players

| Command | Does |
| --- | --- |
| `players`, `kick NAME`, `ban NAME`, `invite NAME`, `role NAME ROLE` | people |
| `save`, `backup`, `backups` | the world |
| `config`, `config reload` | settings, and where each comes from |
| `plugins`, `reload` | plugins and their errors |
| `far`, `far code`, `far new`, `far who` | the invite code |
| `health` | whether it is well, and how many are on |
| `pace` | whether it keeps up: milliseconds for each step, memory and what it sends |
| `stop` | saves and stops |

**Stopping** with `stop`, Ctrl+C, SIGTERM or `docker stop` saves first. If the machine loses power or the server is killed, you lose at most what happened since the last autosave (`autosave_minutes`, 2 by default): a save replaces the old one only once it is wholly on the disk.

**When nobody is on**, the world rests after ten seconds. Farms and machines wait with it. `when_empty = run` keeps them going, for a little processor time.

**The log** goes to standard output, for systemd or Docker to keep. `log_file = logs/server.log` also writes it there, starting a new file every `log_megabytes`.

**Who did what:** `worlds/NAME.admin.log` lists who used a power over people, plugins, hosting or companions.

**Monitoring:** `./bloodcraft-server --health` exits with 0 when the server is well. It fails when nothing answers, and when the last save did not work. `./bcraft pace` says whether the machine is fast enough; see [What size of machine](#what-size-of-machine).

**A world from before 0.2.0** is moved into the larger one when the server opens it: every block, chest, gate and creature of the underworld goes along, and nothing on the surface changes. Before the first save, the old file is put beside the new one as `NAME.blood-world.before`; an older server can still open that one, but not the new one: 0.1.0 and the first trial of 0.2.0 would set it aside as `.bad` and begin an empty world. If the old file can't be copied, because the disk is full or the folder can't be written to, it stays as it is, `--health` fails and the log says why. In the game, people below read and type the same coordinates as ever. The console and `bcraft` count the underworld from its true middle, x = 155,648: add 122,880 to an x that somebody below tells you.

## Backups

A copy is kept in `backups/` at every start and every `backup_hours` (6), if anything changed, and the newest `backups_kept` (12) stay. `backup` makes one now.

    ./bloodcraft-server --backups                                 lists them
    ./bloodcraft-server --restore latest                          the newest one that is sound
    ./bloodcraft-server --restore home-2026-12-22_15-04           a certain one; the start of its name is enough

Stop the server before restoring. The world it replaces is kept as a backup too, so a restore can be undone. Under systemd:

    sudo systemctl stop bloodcraft-server
    sudo -u bloodcraft /opt/bloodcraft/bloodcraft-server --home /var/lib/bloodcraft --restore latest
    sudo systemctl start bloodcraft-server

In Docker:

    docker compose stop
    docker compose run --rm bloodcraft --restore latest
    docker compose up -d

These copies are on the same disk. Now and then, copy `backups/`, `server.conf`, `server.key`, `far/` and `plugins/` to another machine: `rsync -a you@machine:/var/lib/bloodcraft/backups/ my-backups/`.

## Moving a world

A world is one file, the same for the game and the server: `worlds/NAME.blood-world`. In the game's folder it is in `worlds/` too. Stop both sides first.

**From the game to a server:** copy the file into the server's `worlds/`, set `world = NAME`, and start. If `server.conf` exists already, set `mode` to what the world is and leave `seed` empty. Copy your `plugins/` as well if the world uses any.

    scp worlds/home.blood-world you@machine:
    ssh you@machine sudo install -o bloodcraft -m 600 home.blood-world /var/lib/bloodcraft/worlds/home.blood-world

**Back:** copy the file the other way. Your belongings come along: they are kept by your key, which is the same in both.

Owners and roles are saved with the world. In Docker, `docker compose cp home.blood-world bloodcraft:/data/worlds/` copies in; the file must belong to user 10001.

**Moving a server to another machine:** take `server.key` and `far/` along too, and keep both private. Without `server.key` everyone who has been there is told that the server's key changed, and has to choose "Trust the new key" or join once with `--trust`. Without `far/` there is a new invite code.

## Updating

Stop the server, replace the program's folder, start it again. Your worlds and settings are in a different place, or at least in different files:

    sudo systemctl stop bloodcraft-server
    sudo rm -r /opt/bloodcraft
    sudo tar -xzf Bloodcraft-server-linux-x86_64.tar.gz -C /opt && sudo mv /opt/bloodcraft-server-*/ /opt/bloodcraft
    sudo systemctl start bloodcraft-server

If you run it in the folder you unpacked, unpack the new one elsewhere and start it with `--home OLD-FOLDER`. In Docker, `docker compose up -d --build` in the new package's folder; keep that folder's name, since compose names the volume after it.

Older worlds are brought up to date when they are opened, and the save as it was is in `backups/` first. Don't open a world in an older version than the one that saved it: the old one may refuse it, or lose what it doesn't know. Players need the same version of the game as the server, and are told so when they don't have it.

The SDK is updated with the program. Plugins that came along are copied into `plugins/` only once, so your edits stay; delete `plugins/.kept` to get missing ones back.

## Plugins

Put a plugin in `plugins/` and it goes live; docs/PLUGINS.md says how to write one. Compiling needs two things on the server, and it says at the start whether it has them:

- **the Blood compiler**, about 225 MB. It isn't in the download: make the package yourself with `tools/package-server --toolchain`, which adds it as `toolchain/` beside the program.
- **clang 16 or newer and the C library's development files.** On Debian 13: `apt install --no-install-recommends clang libc6-dev`.

Without them, plugins that are already built keep running, and only a new or changed one fails, with a line in `bcraft plugins` that says why.

Each compiler process may use `compile_memory_mb` (2048), and each build `compile_seconds` (120). One that wants more is stopped, the old version of the plugin carries on, and so does the server. At most `compiles_at_once` (2) run at the same time. Allow about 80 MB of disk for each plugin compiled here.

An admin can add and change plugins from their own computer while everyone plays: join the server, then `bcraft push plugins/NAME`. A version that doesn't build or stops at once never replaces the one that runs, and `plugin rollback NAME` brings an older one back. docs/PLUGINS.md has the rest. The server needs the compiler for this too, so the slim image can't.

The language gives plugins no way to reach files, the network or other programs, and on Linux 6.2 or newer a build is also walled off from the server's files, under systemd and in Docker too. But plugins run inside the server's own process and can change your world. Install only what you trust.

## An AI companion on the server

You don't need this to use an AI helper. An admin's own agent runs on the admin's own computer and acts through the game connection with that admin's rights. The packages and images contain no agent.

A server can also have an agent of its own, for admins who have none. It works on the account of whoever sets it up, so it is off by default. In the server's folder:

    ./bcraft agent add claude            or a model or agent server at an address; docs/AGENTS.md lists them
    ./bcraft agent token NAME            if it needs a key: type it when asked. It is kept in .agents/, for this user only
    ./bcraft agent limit dollars 0.5     for each request
    ./bcraft agent limit day 5           for everybody together, each day

Then set `agent = on` in `server.conf` and type `config reload`. `agent = off` stops it at once, and no command in the game can switch it back on. While it is on, `rule serveragent off` pauses it until the next start or reload.

With systemd, put `sudo -u bloodcraft env BLOODCRAFT_HOME=/var/lib/bloodcraft /opt/bloodcraft/` before `bcraft`; with Docker, `docker compose exec bloodcraft`. A program such as Claude has to be installed there first. A model or agent server at an address needs nothing installed, so it suits containers best.

## When something is wrong

| It says | Do |
| --- | --- |
| `I can't listen on port 25077` | Another program or server has it. Set another `port`; players then join `address:port`. |
| `another server is already running in ...` | Stop that one, or give this one its own `--home`. |
| `... is a creative world, and a world keeps the mode it was made with` | Put that mode in the settings, or name a new `world`. |
| `a newer version of Bloodcraft saved ...` | Nothing was touched. Update the server. |
| `... is damaged` | Nothing was touched. `--restore latest`. |
| `could not save ...: No space left on device` | Free some space. It tries again at the next autosave, and players are told meanwhile. |
| `No invite code: ...` | The helper, `tailcat`, must be beside the server; `tools/package-server` puts it there. If it couldn't reach the internet, it tries again each minute. |
| Friends can't connect | On the server's own network, does joining the address it prints work? Then it is the firewall or the router. If not, check `bind`. |
| `That world runs a different version of Bloodcraft` | Update whichever side is older. |

Exit codes: 0 stopped as asked, 1 something went wrong, 2 the settings are wrong.

**Why not one fully static program?** Plugins are shared libraries that the server loads while it runs, and a static program can't do that with either glibc or musl. So it links the system's C library and nothing else, and is built against an old one (2.28) to run nearly everywhere. Alpine and other musl systems need the Docker image.
