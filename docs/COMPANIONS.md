# Companions and `/make`

Someone who thinks can be in the world with you: a companion who follows, guards, gathers, farms, fights beside you
and builds what you ask for, block by block, talking as they go. Or, with `/make`, a pair of quick hands that does one
job and leaves. Who does the thinking is your choice, on your computer, with your account: see [AGENTS.md](AGENTS.md).

    @ivo build a boathouse here          a companion; they come if they aren't here yet
    @ivo,sana build a watchtower         two of them, sharing the work
    @all follow me                       everyone you called
    /make a frost sword that slows       one job, then it is in your hand
    /make a house in front of me
    /make stop      /make undo           undo takes back blocks and plugins, as one step

![A tower a companion built from one sentence](shots/companion-tower.png)

**Tap C** for a line that starts with `@ivo`. **Hold C** for the companion screen: *Ask* (saved prompts with names and
keys, and what you asked before), *Who is here* (orders at a press), *Who thinks* (agents, their address, a test).

## Who may

Owners and admins, from any machine. The agent runs on the asker's computer; what it wants done travels over the
game's own connection and the server checks every line against what the asker may do at that moment. Lose the role and
the next line is refused and the work stops. Leave and it stops too. Whoever it works for, a companion can never change
roles, ban, invite, set the password or move the port.

An owner may also let admins use an agent of the server's own: `rule serveragent on`, see [AGENTS.md](AGENTS.md).

The server writes who asked for what in `worlds/WORLD.made.log`.

## Plain orders

These need no agent and cost nothing: `follow`, `stay`, `come`, `go X Y Z`, `guard` (also with a place), `fight`, `gather 32 ribwood`, `mine hemite`,
`farm`, `home`, `sethome`, `pause`, `resume`, `stop`, `undo`, `leave`. "Follow me, please" works as well. Anything else
goes to their mind.

A new request interrupts the one before, and they are told what they were in the middle of. What was already planned
is still laid unless they change their mind.

## What they know

Each request carries where you stand and look, what you point at (*this*, *here*, *that*), a box if you marked one with
`zone`, and level places in front of you for six sizes, already worked out. `@ivo +see ...` adds a picture of your view.
They remember your likes, their home and what they built in `worlds/WORLD.notes.md`, which you can read and edit.

## Survival

In a survival world, or after `companion mode survival`, they carry real items, gather what they need, use what they
dig up and can be hurt. Someone who lacks a material says so and waits. `companion mode creative` gives them endless blocks.

## For programs: the `companion` commands

Any program that may run commands can direct them, or bring a mind of its own:

| Line | What it does |
|---|---|
| `companion` | who is here, their duty and progress |
| `companion NAME` | one of them: what is planned, between which corners |
| `companion NAME call` | brings them, new or back |
| `companion NAME ORDER` | a plain order, as above |
| `companion NAME begin WORDS` | starts a job: answers with their name, a line of JSON about the place, and the world around |
| `as NAME COMMAND` | acts as them: building commands become plans they lay by hand |
| `companion NAME says WORDS` | a bubble and a line of chat |
| `companion NAME mood thinking\|acting [WORDS]\|idle` | what others see over their head |
| `companion NAME finish done\|failed\|stopped [WHY]` | ends the job |
| `companion NAME note WORDS`, `notes`, `forget WORDS` | what they remember |
| `companion undo` | your latest job, whoever did it |
| `bestow THING [N] WHERE` | `hand`, `satchel`, `front`, `at X Y Z`, `from CREATURE [PERCENT]`, `wild GROUND\|any [CHUNKS]` |
| `region X Y Z X Y Z`, `flat W D` | the world as layers of letters; level ground nearby |

`bcraft mcp --as NAME` gives an MCP client the same as tools: `place_layout`, `read_region`, `find_flat`, `blueprint`,
`deliver`, `undo`, `cancel`, `remember`, `crew` and `wait_built`, beside those in [TOOLS.md](TOOLS.md). With `--as` it gets
no tool that reads or writes a file.

## How it is made

`core/mates.blood` (who they are, orders), `crew_build` (plans laid at a pace, undo), `crew_body` (walking, flying,
fighting, gathering), `crew_jobs` (jobs, notes, limits), `crew_wire` (what clients see, saves), `bestow`;
`game/minds.blood` (running agents for the player here), `crew_draw`, `crew_panel`, `prompts`; `agents/` (every kind of
agent behind one contract). `tools/x crew` plays it all with a fake agent, at the host's keyboard and from another machine.
