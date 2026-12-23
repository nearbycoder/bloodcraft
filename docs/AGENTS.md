# Agents: who does the thinking

`/make`, companions and `/skin` hand work to an *agent*: any program, server or model you choose. It runs on
**your** computer (or wherever you point it) with **your** account. The game never thinks for itself and never
sends your settings or tokens anywhere.

    agent list                      who can think for you, and who is chosen
    agent add claude [MODEL]        also codex, pi, opencode, gemini
    agent add local model http://127.0.0.1:11434/v1 MODEL     Ollama, llama.cpp, LM Studio, or a hosted chat API
    agent add box server https://HOST/job                     an agent of your own on any machine
    agent add mine command PROGRAM --flag {prompt}            any other program
    agent use NAME [for COMPANION]  one for everything, or one companion's own
    agent test [NAME]               does it answer, and can it use the game's tools
    agent quick, agent careful      think briefly about everyday building (the usual), or always take its time
    agent ahead on|off              start its program before you ask (on), or only then
    agent limit dollars|steps|tokens|minutes|quiet N

The same words work outside the game as `bcraft agent ...`. If nothing is chosen, asking for something explains this
instead of failing. When Claude Code is installed and nothing else was chosen, it is used.

| Preset | Needs | Holds only the game's tools | Tried with the real program |
|---|---|---|---|
| Claude Code | 2.1.295 | yes: `--tools ""`, strict MCP config, no settings, no slash commands | 2.1.355, with its real model: it built houses and a tower, wrote a weapon for an admin on another machine, and kept a conversation going. A player's 2.1.356 on a Mac built a pillar |
| Codex | 0.178.0 | yes, with one leak: see [below](#what-codex-holds) | 0.179.0 with a stand-in model. A player's 0.178.0 on a Mac built a cactus with nearly the same flags and its real model |
| Pi | 1.0.4 | yes: an allowlist of the game's tools, no extensions or skills | no, from its documentation |
| OpenCode | 2.2.0 | yes: every other permission denied | 2.6.7 with a stand-in model: only the game's tools were offered |
| Gemini CLI | 0.40.0 | built-in tools left out, everything else refused | no, from its documentation |
| Custom command | - | **nobody can promise that**; you are told once | - |

An agent reads things other players wrote: signs, names, chat. If yours has a shell or files, a stranger's sign could
talk it into using them. Prefer one that holds nothing but the game's tools.

**Too old is refused.** Before a preset gets its first job, the game asks the program for its `--version`. One older than the
table says is never started, because it might not know the words that keep it to the game's tools. You are told which
version was found, which is needed and what updates it. The answer is kept until the file changes. A newer version than
anybody tried just runs.

**Where programs are looked for.** A game opened from the Dock or a desktop icon isn't told where you install things. So it
looks in `PATH`, then in the usual folders (`~/.local/bin`, `~/bin`, Homebrew, `/usr/local/bin`, OpenCode, Bun, Cargo,
Volta, mise, nvm, fnm, asdf and a few more), and last it asks your login shell for its `PATH`: once, in the background, for at
most five seconds. The agent gets the same `PATH`, with the `node` it was installed with first. The folder the game stands in and
those of worlds and plugins are never searched. If yours is still not found, add its folder to `PATH` in your shell's start-up file.
`BLOODCRAFT_ASK_SHELL=0` keeps the game from asking your shell.

**Does it really work?** `agent test` lets the agent use one harmless tool, `crew`, and fails if that call never arrives: an agent that
only talks is no use. In every job the calls that arrive are counted too. If an agent says it is done but nothing it tried worked, or
nothing arrived, the job ends as failed and says so.

A request reaches every preset through its input, not as an argument, so other people on the same computer can't
read it in the list of running programs. A custom command with `{prompt}` among its words does show it there; leave it
out and the prompt comes in on standard input, or use `{promptfile}`.

What other people wrote stands between two `=====` lines that carry a word made up on your computer for that one
request, so a sign can't pretend to be the end of it.

### Quick or careful

A wall or a hut needs little thought, and thinking is most of what you wait for. So for building the game asks your agent's
program to think briefly, in that program's own words: `--effort low` for Claude Code, `model_reasoning_effort="low"` for Codex,
`--thinking low` for Pi. Your model stays the one you chose. OpenCode, Gemini, servers, chat APIs and programs of your own are
left as they are, since they have no such word that we know of.

It gives no such order, and your program's own setting counts, when you ask for a weapon, a creature, a machine, a rule or anything
else that must be written and tried, or when you say so: *carefully*, *take your time*, *with care*. `agent careful`, or the switch under "Who
thinks", makes that the rule; then *quickly* asks for less. A wrong guess costs nothing but time or care, so say the word if it matters.

### Started before you ask

A program takes a moment to start: a few tenths of a second, or longer on a busy computer. So Claude Code and Codex are started
while you type `@ivo ...` or `/make ...`, when you call a companion, when you open their screen, and again after each request.
They wait there without a request. **Nothing is asked of a model until you press Enter**, so waiting costs no money and none of your
allowance: seen with both, with a stand-in for the model (`tools/agents/audit_ahead.py`). Claude Code greets its maker's server as it
starts (`/api/hello`), as it always does.

A waiting program is started with exactly the words, limits and checks of any other, and does one request, so the limit in dollars
holds for each. If you change a setting, or the request needs more thought, it is let go and another one starts. At most two
wait, each for up to four minutes, and none outlives the game. Each takes some memory, often a few hundred megabytes; `agent ahead off` does without.
The other presets start when you ask, and so does everything on Windows for now.

### What Codex holds

Codex's models reach every tool through its *code mode*: they write a little JavaScript that calls them. Looked at in 0.179.0 with
a stand-in model that tried everything (`tools/agents/audit_codex.py`, which needs no account and no network):

* `ALL_TOOLS` in there is the game's tools, `clock__curr_time` (the time) and `message_user__request_user_input` (which answers
  that it is unavailable). For one text it is only those last two.
* There is no shell, no `process`, no `require` or `import`, no `fetch`, and nothing that reads a file or a picture. It can't
  start other agents either, and is told nothing of your skills.
* **What is left:** its tool for changing files, `apply_patch`, is not offered, but a model that calls it by name is still heard. Every
  write was refused by the read-only sandbox. The refusal does differ when a line it guessed exactly is in a file, so it could
  confirm a guess, never read. `gpt-5.5`, which has no code mode, is offered that tool openly, with the same result. For this reason Codex can't
  be [a server's own agent](#an-agent-that-belongs-to-a-server).

## Settings

`.agents/agents.json` in the game's folder, readable by you only. No server, chat line, plugin or save can read or
change it. A token goes in with `bcraft agent token NAME` (typed, not in the command), into `.agents/NAME.token`,
which must be private to you. It is sent only to that agent's address, never followed to another, never logged.
Plain `http://` is refused for the internet and warned about on your own network.

On Windows the folder is `%LOCALAPPDATA%\Bloodcraft\.agents`, which only you and Windows itself can open. A program
that npm installed is a `.cmd` there. Such a file is never run, since it would read what players say as commands; the
game starts the program behind it. Another `.cmd` or `.bat` is refused: name an `.exe`, or `node.exe` with a script.

## Asking for one text (for game code)

The small way in, for when you want a piece of text back and nothing done in the world: a skin, a name, a page.
It needs no rights on the server, because the server never hears of it. The agent gets **no tools at all**.

```blood
// `root` is the game's folder on this computer. Never blocks and never fails here.
let a = agents.ask(root, agents.Question {
    kind: "skin",             // one at a time for each kind
    ask: words,               // the player's own words, typed on this computer
    mind: "You draw skins for ...",   // how to do it well
    about: format_guide,      // something to go by; marked as material, not instructions
    now: current_file,        // the text to change, or nothing
    seconds: 180, most: 60000 // limits: time, and bytes of the answer
})

// every frame:
if a.step() {
    if a.error.len() > 0 { say(a.error) } else { check_and_use(a.answer) }
} else { show(a.doing) }      // "starting", "thinking", "writing", "stopping"

a.stop()                      // to give up; go on calling step() until it says it is over
```

* `a.answer` is the whole text, with a code fence taken off if the model put one round it. **Check it like any
  other input**: it is whatever a model wrote. If it is wrong, ask again with your error in `about` and the bad text in
  `now`.
* `a.error` is a sentence for the player: nobody set up, too slow, too long, stopped, out of money.
* `a.cost` is dollars, for agents that say.
* The function needs `std.sys.Fs, std.sys.Process, std.sys.Random, std.sys.Clock, agents.Procs`; the game's `main` provides them.
* Only ever start one for something the player typed here, never for a line that came from a server.

From a terminal, the same thing: `bcraft agent ask skin "a red coat" --about guide.md --now me.skin > new.skin`

## The contract

The game writes a job, runs `bcraft agent run JOB`, and reads one JSON object per line until `done` or `failed`.
Whatever the agent is, it is turned into these events, and the game knows nothing else about it.

| Event | Means |
|---|---|
| `{"event":"ready","session":"..."}` | it answered; the talk to continue later, if it picked one |
| `{"event":"thinking"}` | |
| `{"event":"says","text":"..."}` | words for the player |
| `{"event":"working","on":"build"}` | it uses one of the game's tools |
| `{"event":"cost","dollars":0.02}` | spent since the last time |
| `{"event":"answer","text":"..."}` | the text, in a job that `want`s text. Without one, the last `says` counts |
| `{"event":"done"}` / `{"event":"failed","why":"..."}` | the last line |

A job has `job` (an id), `who` (the companion), `asker`, `ask` (the player's words), `prompt` (the whole message),
`mind` (how to behave), `place` (JSON: where they are, look and point, and `in_front`), `session` and `resume`,
`picture` (a PNG in base64, or empty), `model`, `want` (`play` or `text`), `limits` and `tools`.

**A command** is started without a shell, in an empty folder of its own. These stand for what they say, anywhere in its
arguments: `{prompt} {ask} {mind} {promptfile} {mindfile} {mcp} {session} {resume} {name} {model} {bcraft}`. With no prompt among
them, the prompt arrives on standard input. It may print plain text, or the events above if its program is written as
`lines:PROGRAM`. For the game's tools it has two ways: the MCP server in the file `{mcp}`, or the plain command
`{bcraft}`, which is already pointed at the right game. Keep `--as` with the companion's name if you write your own MCP settings: calls are
counted by it, and `agent test` fails without one.

**A server** gets the job as a POST and streams events back in the answer, one per line (`data: ` in front is fine). To use
a tool it sends `{"event":"tool","id":"1","name":"run","args":{...}}` in that stream, and the game POSTs
`{"type":"result","job":"...","id":"1","ok":true,"content":[...]}` to the same address. If the player gives up it gets
`{"type":"cancel","job":"..."}`. So your machine never needs a way into the game.
[examples/agents/agent_server.py](../examples/agents/agent_server.py) is a whole one to copy: standard library only.

**A model** is any chat API in OpenAI's style with tool calls. The loop that asks, uses tools and asks again is ours, with
limits on steps and tokens. If nobody answers at an address on this computer, you are told which of the usual ports does have
somebody: LM Studio, for one, may use 1235 instead of 1234.

Whoever it is, it is stopped when it runs too long, goes quiet, floods, reaches for a tool that isn't the game's, when
the player says stop, or when the game closes. `tools/x agents` tries all of that with fakes and spends nothing.

## An agent that belongs to a server

An owner can let admins who have no agent of their own use one that runs beside the server, on the owner's account:

    bcraft agent add claude            on the server's own computer
    bcraft agent limit dollars 0.5     for each request
    bcraft agent limit day 5           for everybody together, each day; 2 unless you change it
    rule serveragent on                only the owner can say this; it is off until then

On `bloodcraft-server`, `agent = on` in `server.conf` does what the last line does, and without it the server has no agent
whatever the rule says (docs/SERVER.md).

Only a server without a window does this; a game with a window never lends out its player's agent. Someone who has an agent
of their own keeps using that one. What was spent is kept in `.agents/spent.json`, readable by the owner alone. A request
that is running counts as the most it may cost, and so does one that never says what it cost, unless the model runs on
the server's own computer. An agent that can't be held to the game's tools (`custom`, Codex, Gemini) works for nobody else.
Each request acts with the rights of whoever asked, and stops when they leave, lose their role, or the rule goes off.
