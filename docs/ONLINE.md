# Playing with friends anywhere

Two people on different networks can play together with an **invite code**. Nobody needs an address, an account or a change to a router.

## Host

Press Escape, then **Friends**, then **Invite code** and **Open by invite code**. **Copy code** puts it on the clipboard; send it to a friend. A server without a window does the same with `bloodcraft --server --far`, and prints the code if a person is at its terminal; `bcraft far code` shows it at any time.

    far                          is it open
    far on | off                 open, or close and say goodbye to those who came this way
    far code                     the code. Works only on the machine the world runs on
    far new                      a new code. The old one lets nobody in; friends already here stay
    far keep on | off            the same code each time this world opens
    far who                      who came by code, and whether directly or through a relay
    far relay NAME | default     meet through relays of your own: a host name, a few with commas, or the https address of a relay list
    far rate KB | off            the most sent each second to everyone on a relay together; 200 unless you change it

With `--far`, nothing listens on your local network. Add `--port 25077`, or turn on **Also friends on my network**, for both.

## Join

In the main menu: **Servers**, **Add a server**, and paste the code. Or:

    bloodcraft --join tcpGFw...

Give the whole code, from `tc` to the end. A world password is still asked for if there is one: `--password WORD`.

A gate in a world can lead to another server too, by address or by code: see [GATES.md](GATES.md).

## What to know

- **The code works like a password.** Whoever has it can come in, unless the world also has a password. By default it is new each time you open the world. If one gets out, press **New code**.
- **Keep the same code** means that anyone who ever had it can come back, until you make a new one. The key behind it is saved in `far/WORLD.key` in the game's folder, readable only by you. If the game finds that others could read the file, it throws the key away and makes a new code.
- **What you send is encrypted from end to end.** Relays pass it on and can't read it.
- **The first contact goes through Tailscale's free relays**, which are rate limited and come with no promise to be up. The game then tries to connect the two machines directly. Where a network prevents that, everything keeps going through the relay. Relays see both internet addresses, when you play and how much is sent.
- **Players connected directly can see each other's internet address.** The host can see that of every guest, and a guest the host's.
- **Nothing contacts anyone until you choose it**: hosting this way, joining with a code, or pressing the download button. No player name, world name or folder is ever given to the helper.
- On a computer shared with others, someone logged in at the same time can see the code a guest joins with in the list of running programs, and can connect to the guest's end of the tunnel. Tailcat takes the code no other way. Use a world password there.

## The helper

The tunnel is [tailcat](https://github.com/tailscale/tailcat) 0.8.0, by Tailscale (BSD-3-Clause), a separate program that the game starts and stops. Every download of the game brings it. The game looks beside itself, then on `PATH`, and refuses any other version, because tailcat promises no stable commands. If it is missing, the *Invite code* page says how to get it on your system.

| | where it comes from |
|---|---|
| Linux | Tailscale's own release. In a copy without it, the page offers to download it, or run `tools/fetch-tailcat` |
| Windows | Tailscale's own release, `tools/release/windows-tailcat.ps1` |
| macOS | built from Tailscale's source, since they offer no Mac download: `tools/release/tailcat` |

Each is checked against a SHA-256 kept in this repository. The sums for Linux and Windows came from `checksums.txt` in the 0.8.0 release, read on 2026-12-22 and 23, and agreed with the digests GitHub listed. The release isn't signed, so this proves the file is the one we tested, not who built it. The one for the Mac is of our own build of the commit that release was made from, which comes out the same wherever it is built.

On Windows the firewall may ask about `tailcat.exe` the first time. If you say no, friends can still join, though more often through a relay. Some virus scanners don't like programs that make tunnels. If yours takes the file away, install the game again.

## How it feels

Measured on 2026-12-22 with two games on one busy machine, so the direct figures say nothing about real distance:

| | code ready | joining | delay at rest | delay while someone rebuilds everything in sight |
|---|---|---|---|---|
| direct | 4 s | 1 s | 18 ms | 30 to 120 ms |
| Tailscale's relay | 4.5 s | 1 s | 70 to 110 ms | 170 to 255 ms |

That heavy building sends about 35 KB a second. The relay carried about 300. Two machines behind different routers haven't been measured.

**How many fit:** guests who are connected directly are limited by your upload and by the helper's work, about 1% of a fast core for each. All guests on a relay together share 200 KB a second (`far rate`). In a simulation that was enough for about 24 people in one crowd, or 60 spread over the land. With more than that, everyone on the relay hears less often about the others, and the game tells the host. `pace` shows how many are on a relay. docs/SERVER.md says what size of machine to plan for.

## For whoever works on this

| | |
|---|---|
| `core/farcode.blood` | reads a code strictly: `core.far_code(text)`, and `core.far_hush(text)` to mention one safely |
| `game/tunnel.blood` | everything that knows tailcat's commands and what it prints, and its version |
| `game/native/tunnel.c` | starting, watching and stopping the program |
| `game/far.blood` | hosting as the menu uses it, and the `far` command |
| `game/far_panel.blood` | the screen. `ui.far_card(desk, hall, panel, x, y, w)` draws it inside another menu |
| `tools/x far` | every check, with a stand-in for tailcat and no network. Part of `tools/x all` |
| `tools/release/far-try GAME BCRAFT OUT` | hosting and joining with the real one on a Mac, on Windows or on Linux, with no window |
| `tools/far-real here\|direct\|relay` | real tailcat. `here` needs no internet; `relay` uses a free shared service, so keep it rare |

A world has one server and any number of ways in. Guests by code arrive on a private socket, one the game made for that helper alone, and are marked `/invite` where others have an address. `core.relayed` knows the mark: they are always strangers from outside, whatever machine the socket is on, and bans go by their key and never by the mark, which they all share.

**Moving to another tailcat:** change the version in `game/tunnel.blood`, `tools/fetch-tailcat`, `tools/release/tailcat` and `tools/release/windows-tailcat.ps1` with their sums, read what changed in its commands and output, then run `tools/x far`, `tools/far-real here` and `tools/far-real direct`.
