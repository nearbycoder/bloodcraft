# Security

What the game protects, what it doesn't, and how to host without regrets. A world made in the menu is for you alone until you open it to friends. A world started from the command line, or with `--server`, is open at once: on TCP port 25077 and every network address, so anyone who can reach your computer can knock.

## Host safely

1. **Set a password**, a long one: `/password three odd words`. Or let in only people you name: `/invite NAME`. An invite code from `/far on` is a way in for anyone who holds it, so a password helps there too.
2. **Start the server as a user of its own** if it runs on a rented machine, never as root. It then can't touch your other files.
3. **Give roles sparingly.** An operator can change and wreck the world. An admin can also add plugins, which are programs that run on your machine. An owner can do nearly everything.
4. **Keep the claim code to yourself.** Whoever types it first owns the world.
5. **Don't want visitors?** `bloodcraft --solo` hosts nothing, `--bind 127.0.0.1` listens to this computer only, and `/host off` closes the door.
6. **Back up** `worlds/`, `server.key` and `player.id`, and keep all three private.

## What is protected

**The connection.** Everything between a player and a server is encrypted and can't be changed on the way: X25519, HKDF-SHA256 and ChaCha20-Poly1305, in `core/veil.blood`. Only a heartbeat, which says that a busy program is still there, goes unsealed, and it can't carry anything. The design is our own and nobody outside the project has reviewed it.

**The server's identity.** A server has a key in `server.key`. Your game writes it to `known_servers` the first time you join, and refuses to join if another key answers there later. If the host says they really did set it up anew, press Trust the new key on the page that says so, or join once with `--trust`. When you move a server, take `server.key` along.

**Who you are.** Your secret is in `player.id` and never leaves your computer. You prove that you hold it by signing, and the proof is good for one connection only, so a server can't use it to enter another server as you. The same goes for passwords: a server never sees the one you typed.

**Names.** Roles, bans and belongings go by key, not by name. Nobody can take the name of someone who is here or who has a role. Names and chat can't hold line breaks, control characters or invisible letters.

**What guests may do.** Every command passes one check in `core/roles.blood`. A plugin can't touch roles, hosting or other plugins, and an AI companion can't do anything about people. A world's mode, creative or survival, is set when it is made, and no command changes it.

**The record.** `worlds/NAME.admin.log` says who used, or tried to use, a power over people, plugins, hosting or companions. It leaves out passwords, claim codes and what was asked of a companion. Only you can read it. Building isn't recorded. What companions were asked and made is in `worlds/NAME.made.log` and `worlds/NAME.notes.md`, which have no special protection.

**Rude visitors.** One household gets ten connections. A visitor who says nothing is let go, chat and questions are limited, and wrong passwords make the guesser wait. Broken messages end that visitor's connection, not the server.

**Rude servers.** Your game checks everything a server sends: numbers, sizes, counts, text, pictures, sounds and songs. A damaged or endless sound file ends in silence. A server can still show you whatever it likes, so don't type a password into something a world shows you.

**Plugins sent from elsewhere.** Only an admin or the owner can send one, and it is written to the record. It is built and tried like any other, and `plugin rollback NAME` brings the last good version back.

**World files from others.** A damaged file is refused. Roles in it count for nothing on your machine unless you made it.

**Plugins.** The compiler refuses plugin code that reaches for files, the network, other programs or raw memory. On Linux 6.2 or newer the build is also walled in: it sees the compiler and its own folder, and from Linux 6.7 it can't open TCP connections. On macOS and Windows there is no such wall; on Windows only its time and memory are limited. A plugin that crashes, hangs for a second or takes over 512 MB is stopped.

**Tools on this computer.** `bcraft` talks to the game through a socket that only your user can open. Any program you run as yourself can use it, with all of the host's powers.

**AI companions.** Whoever asks thinks for themselves: the agent runs on their computer, with their account. Only what you do there can start one or choose which it is. Its program may start while you type and wait, but it is given nothing to do until you ask. A server, a plugin, another player or a tool on the control socket can't, and a server never sees your settings or tokens. The ready-made choices start the agent without a shell and with the game's tools only; [AGENTS.md](AGENTS.md) has a table of what each can still do. A program too old to understand those limits is never started. Programs are looked for in your own folders and your shell's `PATH`, never in the game's current folder, a world or a plugin. Codex was tried by a stand-in model that attempted a shell, files, writing and the network: nothing got through, except that it can find out whether a file holds a line it guessed exactly. Your request reaches it as input, not as a command-line option. What a server says stands between marks with a word it can't know. Tokens sit in files only you can read, and plain `http://` to the internet is refused.

**The server's own agent.** Off until the owner turns it on with `rule serveragent on`, and only with an agent that can be held to the game's tools. Each request and each day has a limit in dollars.

## What is not protected

- **The first meeting with a server is taken on trust.** Someone in between at that very moment stays in between. To be sure, ask the host to read out what `/host key` says, and compare it with the line in your `known_servers`.
- **A dishonest server can guess at a weak password** you gave it, for as long as it likes. Use one you use nowhere else.
- **Servers can recognise you.** You show every server the same public key, so two of them can tell that you are the same player.
- **Plugins run inside the server.** If the compiler has a hole, a plugin can do what the server's user can. On older kernels the compiler's rules are the only wall. Read what you install, and make only people you trust admins.
- **AI companions read what others write**, on signs and in chat, and may be talked into silly things in the world. They hold no tools outside it, unless you chose a program that brings its own: then a stranger's sign may reach your files. The game says so once, when you add such a program.
- **Someone with enough machines can fill the server or the line.** The limits stop one household, not a flood.
- **Your files are only as private as your account.** Nothing in the game's folder is encrypted. That includes `places`, which holds the server passwords and invite codes you chose to keep.

## Invite codes

[ONLINE.md](ONLINE.md) says what players should know. This is what the game does about it.

**What a code gives.** One connection to this world's own door: a private Unix socket in a folder only this user can open. The helper is started with that one mapping, so its shell, files, exec, web and exit-node services never run. `tools/far-real here` tries each of them, and other ports, from the far end. A guest then meets the same door as anyone else: password, bans, invitations and roles.

**Who a guest is.** Always a stranger from another machine. The marker is `/invite`, never a loopback address, and nothing treats it as this machine. The game asks the system which program is at the other end, and takes only the helper it started: other programs of the same user are turned away. Bans go by key. Wrong passwords from everyone who came by code share one limit.

**Where the code goes.** To the host's screen, as dots until asked for; to the clipboard, when Copy is pressed; to a terminal, if a person is at it. Never to a log, a save, a guest, a plugin or a companion. `far` needs the Host power and works only on the machine itself.

**The helper.** Its version and the download's SHA-256 are pinned, and it is started directly, never through a shell, with a code that has passed a strict reader as one argument. A code naming a relay on a private network is refused, so a code can't aim it at machines around the guest. It gets a short list of environment variables, a private home folder and no way to gain rights, and the system ends it if the game dies.

**On each system.** Linux: the folder and socket are the user's alone (0700 and 0600), the other end is asked for with `SO_PEERCRED`, and the kernel ends the helper with the game. macOS: the same, with `LOCAL_PEERPID`, and a second small process that waits for the game's end. Windows: a local socket too, in a folder made for this user and Windows itself. Windows lets anybody walk past a folder's list of who may enter, so the game checks the list on the socket before it opens the door, asks for the other end with `SIO_AF_UNIX_GETPEERPID`, and starts the helper in a job that ends with the game. `tools/release/far-try` knocks as another user and as another program on the Mac and on Windows. Administrators can always get past all of this.

**What is left of the risk.**

- Tailcat 0.8.0 takes a guest's code only as an argument, so other users of the same computer can see it in the process list while they play.
- The guest's end of the tunnel is a port on 127.0.0.1, which other users of that computer can reach. They meet the world's door, as with the code itself.
- Whoever has a kept code can come back until it is replaced. Its key is in `far/WORLD.key`, mode 0600.
- The relays learn who talks to whom, when and how much.
- Tailcat's release isn't signed, and its authors promise no stability. We read its source at 0.8.0; we haven't audited it.

## For people who change the game

- A trap in Blood ends the program, so one that a visitor can reach stops the server for everyone. Read numbers with `get_f`, `get_v` and `get_i`, check ids before you index, cap every count, and mind that `u32` can't go below zero.
- Text from a peer goes through `tidy` and `clip` before it is shown, kept or passed on.
- Ask `Server.may` before an action that isn't a command, and never judge by name or address. Someone who came through a tunnel also arrives from this machine.
- New kind of message? Add it to `core/fuzz_tests.blood`.

    tools/x fuzz 0:20     clients and servers sending each other nonsense; seeds from 0, 20 of them
    tools/x guard         what plugins, their builds, companions and local tools must not manage
    tools/x net           the sealed line, known servers, and full halls, over real sockets

Found a hole? Tell whoever runs the project privately before you tell the world.

## The Mac app

The app is signed, looked over by Apple, and runs under the hardened runtime, which keeps other programs from putting code into it. There is one exception: it may load libraries signed by somebody else (`com.apple.security.cs.disable-library-validation`), since a plugin you write is compiled on your own Mac.

- **What that opens.** Whoever can already write to `~/Library/Application Support/Bloodcraft` as you could put a library there that the game loads. They could as well start any program as you, so this gives them nothing new. What the game may do on your Mac is what you allowed it: the local network, and nothing else it has to ask for.
- **What stays shut.** Other people's plugins never reach your Mac as libraries. A server runs its own, and a plugin's source is compiled with no access to files, the network or C code.
