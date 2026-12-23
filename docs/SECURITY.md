# Security

## Invite codes

[ONLINE.md](ONLINE.md) says what players should know. This is what the game does about it.

**What a code gives.** One connection to this world's own door: a private Unix socket in a folder only this user can open. The helper is started with that one mapping, so its shell, files, exec, web and exit-node services never run. `tools/far-real here` tries each of them, and other ports, from the far end. A guest then meets the same door as anyone else: password, bans, invitations and roles.

**Who a guest is.** Always a stranger from another machine. The marker is `/invite`, never a loopback address, and nothing treats it as this machine. The socket checks that whoever connects is the helper the game started. Bans go by key. Wrong passwords from everyone who came by code share one limit.

**Where the code goes.** To the host's screen, as dots until asked for; to the clipboard, when Copy is pressed; to a terminal, if a person is at it. Never to a log, a save, a guest, a plugin or a companion. `far` needs the Host power and works only on the machine itself.

**The helper.** Its version and the download's SHA-256 are pinned, and it is started directly, never through a shell, with a code that has passed a strict reader as one argument. A code naming a relay on a private network is refused, so a code can't aim it at machines around the guest. It gets a short list of environment variables, a private home folder and no way to gain rights, and the kernel ends it if the game dies.

**What is left.**

- Tailcat 0.8.0 takes a guest's code only as an argument, so other users of the same computer can see it in the process list while they play.
- The guest's end of the tunnel is a port on 127.0.0.1, which other users of that computer can reach. They meet the world's door, as with the code itself.
- Whoever has a kept code can come back until it is replaced. Its key is in `far/WORLD.key`, mode 0600.
- The relays learn who talks to whom, when and how much.
- Tailcat's release isn't signed, and its authors promise no stability. We read its source at 0.8.0; we haven't audited it.
