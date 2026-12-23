# Railways

Hold rails, press the right button where a line should start, look where it should end, and let go. While the button is down you see the line as a ghost, with what it takes and what you have. The wheel changes how it goes: along the ground, an even bridge, an even tunnel, both, or straight up walls. Left mouse calls it off. Z takes the last line back and returns its blocks. With pulse rails in hand the line is a powered one.

The same from a console, a plugin or an agent: `rail X Y Z to X Y Z [bridge] [tunnel] [powered] [climb]`, and `rail undo`. The answer says how many rails, supports and holes it took, or why it can't be laid. Undo gives back what it takes up, and no more: a block that was dug out goes back only out of your bag.

## Rails

| Rail | What it does |
| --- | --- |
| spinerail | plain line; bends, climbs a step and joins by itself |
| pulserail | pushes while it has a pulse or wired power, brakes without; a pulse reaches eight pulse rails along |
| forkrail | goes straight or turns off; thrown by hand, by a pulse, or by a driver leaning left or right |
| crossrail | two lines cross and never join |
| wayrail | lets carts through one way only; click or pulse it to turn it round |
| senserail | gives a pulse while something is on it. Click for what counts: any cart, ridden, loaded, engines, or how full it is, 0 to 15 |
| holdrail | stops a cart until a pulse, then sends it off. Click for which way: onward, back, or one side always |
| tiprail | with a pulse, riders get out and cargo falls off |
| loadrail, droprail | trade with boxes, machines, belts, arms, ducts and vats around them; a pulse tells carts to pass by. Click to make them stay until full or empty |
| griprail | runs up walls and along ceilings; carts hold on. A pulse stops them there |

A pulse is any signal beside, under or over the rail. A **thrumstone** gives one for good, so a powered line needs nothing else.

## Trains

Park carts near each other and sneak-click one to couple it, again to take it off. A train is one thing that follows its line, so carts can't drift apart or pass through each other. The **heartwagon** pulls: put anything that burns in its box, or in any cart behind it, or run it over live pulse rails. Get in with its screen: W and S move the lever, A and D choose at forks, ctrl brakes, space whistles. The other carts are the trundle, the pewcart (four seats), the hodcart (cargo), the vatcart (liquid) and the slatcart (flat, a little of everything).

## Trains that run themselves

Put a **station** beside the line at two places. Right-click the engine and press *run by itself*: it goes to every station it can reach in turn, finds its way through forks, and waits eight seconds at each. No wiring. Click stations on its screen to make a list of your own, and *wait* to choose what it waits for: a time, until full, until empty, or a pulse at the station. A station gives a pulse while a train stands there.

Put a **signal post** beside the line wherever a stretch begins or ends. A train goes past one only when the stretch behind it is free, so two trains never meet. A single line with a loop where they pass needs a post at each end of each stretch: six. Nobody is let into a short stretch with a fork or crossing in it unless the one beyond is free too, so a train never stops where it shuts another in. An arm down and red means taken. A post gives a pulse while a stretch beside it is taken; click it and it obeys a pulse instead, and shuts while it has one.

Commands: `trains`, `stations`, `station [X Y Z] NAME`, `run TRAIN [off]`, `route TRAIN Mill full, Quarry 10`, `couple TRAIN`, `uncouple VEHICLE`, `throttle TRAIN -1..1`, `whistle TRAIN`. Events, each with its place at the end: `rail hold TRAIN`, `rail tip CART`, `rail couple TRAIN`, `rail arrive|depart TRAIN STATION`, `rail whistle TRAIN`; and `rail laid COUNT PLAYER`. A goal can wait for one: `on=rail:arrive`.

## With nobody near

Trains keep running wherever they are, and it costs little: a train is a place along a line and a speed, and only the blocks of its own rails are looked at, from what was built, without loading the land. One that stands still is looked at four times a second. Measured on a busy machine: 200 carts rolling over 5,000 rails take 0.76 ms of each 16.7 ms step, standing ones next to nothing. Machines and boxes at a far station work as far as factories do anywhere. All of it is in the save: lines, coupled trains, timetables, who is waiting, and names.

## What can't be done

- A slope is one block up for each block along. Steeper is a gripping rail, straight up.
- Plain rails join any neighbour. Two lines side by side need a gap, or the laying tool, which locks each to its own.
- Rails over slabs lie half a block lower and join either way; over stairs they climb a block at a time. A flat picture from a texture pack can't lie lower, so there they keep their own shape.
- A bend can't be on a slope, and a fork, crossing or working rail lies level or straight.
- `climb` goes up and down walls. Ceilings are laid by hand, one gripping rail at a time.
- One drag is one corner at most, and 512 blocks by command. Join drags for more.
- A train has 24 carts at most, and a world 200 vehicles.
- An engine doesn't turn round. It runs as well backwards.
- Posts stop trains and loose carts, but a cart sent down a long ice-steep run at top speed needs a dozen blocks to stop: put the post that far ahead.

## Inside

`rail_path.blood` is geometry: which rail joins which, and curves with no kink at a join. `train.blood` rolls a train along its path; `trains.blood`, `train_meet.blood` and `train_wire.blood` are the world's side, meetings, and the network. `rail_works.blood` is what each rail does; `rail_way.blood`, `rail_auto.blood` and `rail_posts.blood` find ways, keep timetables and mind the posts; `rail_lay.blood` plans a line without changing anything, and both the ghost and the server use it. On the wire a train is its line, place and speed; watchers roll it on themselves and close any difference with a spring, so 120 ms and lost packets stay invisible. New sounds are the `NOTE_` numbers in `rail_cmd.blood`.
