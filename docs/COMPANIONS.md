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

**Blocks too.** What is certain needs no agent either, and begins in the same moment:

    @ivo remove this wall                 this, this block, these blocks, this tree, what you just built, the box
    @ivo move it 3 to the left            right, up, down, forward, closer, north ... or: move it here
    @ivo copy this wall 5 forward         without a number, right beside it
    @ivo make this wall 2 taller          or wider, or: extend it 4 to the right
    @ivo replace this with glass          make that gold; replace the glass with brick
    @ivo turn it around                   left, right, 90 degrees
    @ivo fill the box with stone          put a wall around the box; make a wood floor in the box
    @ivo build a wall 9 long and 4 high of brick here
    @ivo put a lamp here                  light it up; light up the box
    @ivo again                            the same once more, one step further

*This* is what you point at, *it* what was moved or built last, and *the box* what you marked with `zone` or the mason
wand. Left and right are yours. A wall is the upright sheet you point at, with its windows when it moves; only blocks
somebody placed count, never the land. What a coffer holds and a sign says moves along, and `undo` takes one order back
as one step. If anything isn't certain, or stands in the way, nothing is touched: they say so, or their mind thinks
about it as with any other request.

A new request interrupts the one before, and they are told what they were in the middle of. What was already planned
is still laid unless they change their mind.

## How fast they work

They show at once that they heard you: they turn to you or to what you point at, a ring lights up around them, and
if you named a place they set off while they still think.

How long they think is up to whoever thinks for them. For building they are told to think briefly; say *carefully* or *take your time*
when it matters. [AGENTS.md](AGENTS.md#quick-or-careful) says more. They lay the first part of a building while they plan the rest.

In a creative world up to 200 blocks take about a second, a house two, a hall of 6,000 blocks six. Each block
flies from their hand on a thread of light, up to 26 blocks far, and they come closer for what is farther. They
stay until the last block is down and say they are done only then. Send them elsewhere in the middle and they finish
at once, still by thread, before they go. In a survival world they put the rest off instead: `resume` goes on with it.

`companion NAME speed slow` has them walk up and lay block by block, for those who like to watch. `speed usual` goes
back. A world remembers which of the two you chose; a number from 0.05 to 50 sets the pace exactly until it is closed.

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
| `companion NAME work WORDS` | does a block order at once, or says `unsure` and changes nothing |
| `companion NAME begin WORDS` | starts a job: answers with their name, a line of JSON about the place, and the world around |
| `as NAME COMMAND` | acts as them: building commands become plans they lay by hand |
| `companion NAME speed [slow\|usual\|N]` | how fast they lay blocks; alone, says it |
| `as NAME shift\|clone\|spin\|replace X Y Z X Y Z ...` | moves by EAST UP SOUTH, copies to X Y Z with TURNS, turns by TURNS, or changes FROM into TO |
| `companion NAME says WORDS` | a bubble and a line of chat |
| `companion NAME mood thinking\|acting [WORDS]\|idle` | what others see over their head |
| `companion NAME finish done\|failed\|stopped [WHY]` | ends the job |
| `companion NAME note WORDS`, `notes`, `forget WORDS` | what they remember |
| `companion undo` | your latest job, whoever did it |
| `bestow THING [N] WHERE` | `hand`, `satchel`, `front`, `at X Y Z`, `from CREATURE [PERCENT]`, `wild GROUND\|any [CHUNKS]` |
| `region X Y Z X Y Z`, `flat W D` | the world as layers of letters; level ground nearby |

`bcraft mcp --as NAME` gives an MCP client the same as tools: `place_layout`, `read_region`, `find_flat`, `blueprint`,
`change_box`, `deliver`, `undo`, `cancel`, `remember`, `crew` and `wait_built`, beside those in [TOOLS.md](TOOLS.md). With `--as` it gets
no tool that reads or writes a file.

## How it is made

`core/mates.blood` (who they are, orders), `crew_build` (plans laid at a pace, undo), `crew_words` and `crew_work` (block orders without a mind), `crew_cast` (that pace, how far they reach, what others see of it), `crew_body` (walking, flying,
fighting, gathering), `crew_jobs` (jobs, notes, limits), `crew_wire` (what clients see, saves), `bestow`;
`game/minds.blood` (running agents for the player here), `crew_draw`, `crew_panel`, `prompts`; `agents/` (every kind of
agent behind one contract). `tools/x crew` plays it all with a fake agent, at the host's keyboard and from another machine; `tools/x quick` says how long they take.
