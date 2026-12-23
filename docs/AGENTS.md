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
    agent test [NAME]               a harmless hello
    agent limit dollars|steps|tokens|minutes|quiet N

The same words work outside the game as `bcraft agent ...`. If nothing is chosen, asking for something explains this
instead of failing. When Claude Code is installed and nothing else was chosen, it is used.

| Preset | Holds only the game's tools | Tried with the real program |
|---|---|---|
| Claude Code | yes: `--tools ""`, strict MCP config, no settings, no slash commands | 2.1.355, with its real model: it built houses and a tower, wrote a weapon for an admin on another machine, and kept a conversation going |
| Codex | shell, browser and apps are switched off and the sandbox is read-only, but it can still view local pictures | 0.179.0 with a stand-in model: no shell, no file tools were offered |
| Pi | yes: an allowlist of the game's tools, no extensions or skills | no, from its documentation |
| OpenCode | yes: every other permission denied | 2.6.7 with a stand-in model: only the game's tools were offered |
| Gemini CLI | built-in tools left out, everything else refused | no, from its documentation |
| Custom command | **nobody can promise that**; you are told once | - |

An agent reads things other players wrote: signs, names, chat. If yours has a shell or files, a stranger's sign could
talk it into using them. Prefer one that holds nothing but the game's tools.

A request reaches every preset through its input, not as an argument, so other people on the same computer can't
read it in the list of running programs. A custom command with `{prompt}` among its words does show it there; leave it
out and the prompt comes in on standard input, or use `{promptfile}`.

What other people wrote stands between two `=====` lines that carry a word made up on your computer for that one
request, so a sign can't pretend to be the end of it.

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
`{bcraft}`, which is already pointed at the right game.

**A server** gets the job as a POST and streams events back in the answer, one per line (`data: ` in front is fine). To use
a tool it sends `{"event":"tool","id":"1","name":"run","args":{...}}` in that stream, and the game POSTs
`{"type":"result","job":"...","id":"1","ok":true,"content":[...]}` to the same address. If the player gives up it gets
`{"type":"cancel","job":"..."}`. So your machine never needs a way into the game.
[examples/agents/agent_server.py](../examples/agents/agent_server.py) is a whole one to copy: standard library only.

**A model** is any chat API in OpenAI's style with tool calls. The loop that asks, uses tools and asks again is ours, with
limits on steps and tokens.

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
