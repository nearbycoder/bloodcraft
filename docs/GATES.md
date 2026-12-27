# Gates

A gate is a ring of bone with a heart in its crown. Step in, and you step out of another gate: across the world, in the realm below, or on somebody else's server.

![Walking into the Morrowless, one frame after another](shots/crossing-realm.png)

## Build one

You need hemite, sunshards and clotjelly, and a forge. For the narrowest gate:

| Part | Made from | How many |
|---|---|---|
| gaterib | 3 bonebricks and 1 hemite make four, by hand | 9: seven for the ring, two for the socket |
| gate socket | 2 gateribs and 2 hemite, at a forge | 1 |
| wayheart | 3 clotjellies and 2 sunshards, at a forge | 1 |

Hemite lies in stone below height 44 and sunshard below height 18. Clots drop the jelly.

There are four shapes. `S` is the socket, `R` a rib, and the dots stay empty. The lowest rib goes into the ground, so that you can walk in.

        needle        eye         almond        halo

                                    S           RSR
                                   R.R         R...R
          S           RSR         R...R       R.....R
         R.R         R...R        R...R       R.....R
         R.R         R...R        R...R       R.....R
         R.R         R...R         R.R         R...R
    ______R___________RRR___________R___________RRR_____

        7 ribs      11 ribs      11 ribs      15 ribs

![The outline of a narrow gate on the ground](shots/portals-outline.png)

You don't have to remember them. Hold a gaterib or a gate socket and look at the ground, and an outline shows where each part goes. Orange marks what has to be dug away first. The outline follows what already stands: put three ribs side by side and it becomes a wider gate.

Nothing holds the socket up at first. Set any block on top of a rib beside it and place the socket against that block's side. The block may go or stay.

Then use the wayheart on the socket. The opening fills, and the gate is open. Break a rib and it closes; sneak and use the crown with an empty hand to take the heart back.

## Where it leads

- **Without a name**, to the matching place in the other realm: from the moor to the Morrowless, and back. If no gate stands there, one grows. The first time takes a moment.
- **With a name**, to the gate that has the same name. Use the crown to name a gate. Three or more with one name make a ring, each leading to the next.
- **To another server**, if the owner of the world or an operator tunes it. Use the crown and give an address such as `play.example.org`, or an invite code ([ONLINE.md](ONLINE.md)).

Walk up to a gate and the far side shows through it once it is ready. You see it as it is over there, by its own daylight and weather. Then you can walk in without stopping. If it isn't ready yet, you wait in the opening for a moment. The passage you then see rushes past; with **Reduced motion** on in Settings it is a plain dark fade instead.

## Gates to another server

![Walking from one server to another, one frame after another](shots/crossing-server.png)

- **You are asked first.** Nothing is sent to the other server until you say yes: `y` for this once, `g` to always trust this gate. Walk away and nothing happens.
- **What you carry stays behind.** You arrive as a newcomer, or as whoever you were there last time. Your things wait where you left them.
- **Nothing secret goes along.** A password for the first server is never sent to the second. If that one wants a password, you are asked for it.
- **An invite code in a gate is handed to everyone who steps in**, and lets whoever holds it join that world. Use one you are happy to share.

## Commands

    gate                                  every gate, where it is and where it leads
    gate X Y Z [needle|eye|almond|halo] [NAME]
    gate X Y Z server HOST[:PORT] [NAME]
