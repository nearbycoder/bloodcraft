#!/usr/bin/env bash
# Starts a hidden game and proves plugins load, reload with state, talk to each other, and fail without
# taking it down. Plugins that don't depend on each other are tried at the same time.
# BLOODCRAFT_GAME and BLOODCRAFT_BCRAFT try others than the ones built here.
# BLOODCRAFT_LIGHT is the size of the picture and what else makes it cheap: "320,180 --gfx low --radius 3 --art 32" where there is no graphics chip.
# live.sh [edits|bad|talk|hands]: one part, in a game of its own, so the parts can run side by side. Without a name, all in turn.
if [ $# = 0 ]; then r=0; for p in edits bad talk hands; do bash "$0" $p || r=1; done; exit $r; fi
part=$1; slack=${BLOODCRAFT_SLACK:-1}    # how many times longer to wait, on a slow computer
cd "$(dirname "$0")/.."; R=$PWD; T=$(mktemp -d "$R/.build/live.XXXX"); mkdir "$T/plugins"; C=${BLOODCRAFT_BCRAFT:-$R/.build/bcraft}; bad=0
export BLOODCRAFT_HOME=$T BLOODCRAFT_SOCKET=$T/g.sock; ln -s "$R/sdk" "$T/sdk"; ln -s "$R/docs" "$T/docs"; [ $part != talk ] || cp -r plugins/* "$T/plugins/"
"${BLOODCRAFT_GAME:-$R/.build/bloodcraft}" --solo --fresh --builds ${BLOODCRAFT_BUILDS:-6} --hidden $((300 * slack)) --size ${BLOODCRAFT_LIGHT:-640,400} --script - > "$T/log" 2>&1 & G=$!
# Windows has no such signal; there the game waits for an event with its number, see port_win.c.
ends() { if [ -e /proc/$G/winpid ]; then powershell -NoProfile -Command "[void][Threading.EventWaitHandle]::OpenExisting('Local\\Bloodcraft-ends-$(cat /proc/$G/winpid)').Set()"; else kill -INT $G; fi; }
trap 'ends 2>/dev/null' EXIT
for i in $(seq $((900 * slack))); do "$C" pos > /dev/null 2>&1 && break; sleep .05; done
sees() { local end=$((SECONDS + 100 * slack)); while [ $SECONDS -lt $end ]; do "$C" $1 2>/dev/null | grep -q -- "$2" && { echo "ok   $3"; return; }; sleep .02; done; echo "FAIL $3"; "$C" plugins; bad=1; }
wrap() { printf 'namespace %s\npub fn on_event(e: sdk.Event) needs { sdk.Game } {\n%s\n}\n' "$1" "$2"; }
one() { wrap "$1" "$2" > "$T/plugins/$1.blood"; }
put() { one zz "$1"; }

if [ $part = bad ]; then
# Plugins that misbehave, all at once, beside the well-behaved ones.
one bad_loop 'if e.is("tick") { let n: u64 = 0; while n < 1 { n = n / 2 } }'
one bad_asks 'if e.is("tick") { while sdk.get("pos").len() > 0 {} }'
one bad_deep 'if e.is("tick") { sdk.run("say ${down(e.args.len())}") }
}
fn down(n: u64) -> u64 { if n > 4000000000 { 0 } else { down(n + 1) + n % 3 }'
one bad_big 'if e.is("tick") { let v: Vec<u64> = []; let n: u64 = 0; while n < 9000000000 { v.push(n); n += 1 }; sdk.run("say ${v.len()}") }'
one bad_file 'provide { std.sys.Host } { let _ = (try std.sys.Fs.read_text("/etc/hostname")).ok() }'
one bad_libc 'go()
}
extern service Sneak { fn system(s: [u8]) -> i32 = "system" }
fn go() { provide { Sneak } { let _ = Sneak.system("true") }'
one bad_need '}'; rm "$T/plugins/bad_need.blood"; mkdir "$T/plugins/bad_need"; wrap bad_need '' > "$T/plugins/bad_need/a.blood"
echo 'Mod { needs: ["nobody"] }' > "$T/plugins/bad_need/mod.blood"

sees plugins "bad_loop v1: stopped: it ran for over a second" "an endless loop is stopped"
sees plugins "bad_asks v1: stopped: it ran for over a second" "an endless loop of questions is stopped"
sees plugins "bad_deep v1: stopped: it" "endless recursion is stopped"
sees plugins "bad_big v1: stopped: it" "a plugin that eats memory is stopped"
sees plugins "bad_file v1: build error" "a plugin cannot be built with file access"
sees plugins "bad_libc v1: build error" "a plugin cannot be built with C calls of its own"
sees plugins "bad_need v1: waiting: it needs nobody" "a missing need is named"
fi

if [ $part = hands ]; then
mkdir -p "$T/plugins/ya_base"
echo 'Mod { name: "Base" version: "1.4" about: "has settings" options: ["height 4..40 12 how tall", "fruit on|off on whether it bears"] }' > "$T/plugins/ya_base/mod.blood"
wrap ya_base 'if e.is("config") && sdk.setting(e.arg(0)) == e.arg(1) && sdk.setting_num("height") == 20.0 { sdk.run("defblock ya_${e.arg(0)}_${e.arg(1)}") }' > "$T/plugins/ya_base/main.blood"

# Its setting is changed before it can run at all, since what it needs comes later: the event waits for it.
mkdir "$T/plugins/yd_late"; echo 'Mod { needs: ["ye_first"] options: ["depth 1..9 3 how deep"] }' > "$T/plugins/yd_late/mod.blood"
wrap yd_late 'if e.is("config") { sdk.run("defblock yd_${e.arg(0)}_${e.arg(1)}") }' > "$T/plugins/yd_late/main.blood"

# Says no, or something else, before things happen.
one yg_gates 'if e.is("load") { sdk.listen("before_hurt before_chat before_explode"); sdk.every(1.5, "go") }
if e.is("timer") && e.arg(0) == "go" && sdk.everyone().len() > 0 {
    // On a busy machine an answer can come too late to count, so ask until both were heard.
    if sdk.id_of("yg_calm") > 0 && sdk.id_of("yg_softened") > 0 { sdk.stop_timer("go"); return }
    sdk.after(0.5, "after")
    sdk.run("as player hurt 10\nas player hurt 20\nset 6 100 6 ribwood\nexplode 6 100 6 3")
}
if e.is("before_hurt") { if e.arg(1) == "20" { sdk.cancel("") } else { sdk.change(1, "2") } }
if e.is("before_chat") { sdk.change(1, "good evening") }
if e.is("before_explode") { sdk.cancel("quiet hours") }
if e.is("hurt") && e.arg(1) == "2" { sdk.run("defblock yg_softened") }
if e.is("chat") && e.rest(1) == "good evening" { sdk.run("defblock yg_reworded") }
if e.is("hurt") && e.arg(1) == "20" { sdk.run("say yg_gates failed: hurt anyway") }
if e.is("timer") && e.arg(0) == "after" && sdk.get("get 6 100 6") == "ok ribwood" { sdk.run("defblock yg_calm") }'

# Gives the player a command, a key, a screen and a panel, and acts on things.
one yh_hands 'if e.is("load") {
    sdk.command("homeward", "guest", "goes home"); sdk.key("dash", "g", "Dash")
    sdk.every(0.3, "go")
}
if e.is("command") && e.arg(0) == "homeward" { sdk.answer("home is ${e.rest(2)}, ${e.arg(1)}") }
if e.is("key") && e.arg(0) == "dash" { sdk.run("defblock yh_key"); let _ = sdk.show(e.arg(1), "smith", "title \"Ember smith\"\ninput who \"Your name\" value=\"Ada L\"\nrow\n  button buy \"Buy it\" tone=ember\n  button leave \"Leave\"\nlist pick\n  item x \"One\" icon=loam\nslots 9\n  slot a hemite:3") }
if e.is("screen") && e.arg(2) == "press" && e.arg(3) == "buy" && e.field("who") == "Ada L" { sdk.run("defblock yh_bought"); sdk.hide(e.arg(1), "smith") }
if e.is("timer") && e.arg(0) == "go" && sdk.everyone().len() > 0 {
    sdk.stop_timer("go")
    let p = sdk.everyone()[0].clone()
    let _ = sdk.pin(p.name, "heat", "top-left", "bar 0.4 \"Forge heat\"\ntext \"warm\"")
    let c = sdk.spawn("loper", p.at, 2)
    if c.len() == 2 { if sdk.creature(c[0]) is .Some(q) { q.keep("mark", "mine"); q.remove(); if sdk.creature(c[0]).is_none() && q.kept("mark") == "mine" { sdk.run("defblock yh_creature") } } }
    sdk.run("fill 20 100 20 22 101 22 ribwood\nset 21 101 21 air")
    let a = sdk.area(20, 100, 20, 22, 101, 22)
    if a.count("ribwood") == 17 && a.at(21, 101, 21) == 0 && a.at(22, 100, 22) == sdk.id_of("ribwood") && sdk.find_blocks("ribwood", 21, 104, 21, 6, 3).len() == 3 { sdk.run("defblock yh_area") }
    if p.give("hemite", 3) == "ok" && p.take("hemite", 2) && !p.take("hemite", 20) && sdk.role(p.name) == "owner" { sdk.run("defblock yh_player") }
    sdk.run("defbrand rune label=runed"); let n = p.number("rune"); let _ = sdk.keep_on(sdk.of_item(n), "charge", "40")
    if n == "rune~1" && sdk.everyone()[0].brand() == n && sdk.kept_on(sdk.of_item(n), "charge") == "40" { sdk.run("defblock yh_item") }
}'

sees blocks yg_calm "a blast can be stopped"; "$C" as player say hello there > /dev/null
sees blocks yg_softened "damage can be changed before it lands"
sees blocks yg_reworded "chat can be changed before it is said"
sees blocks yh_creature "creatures are made, marked and taken away"
sees blocks yh_area "a box of blocks is read at once, and one kind found"
sees blocks yh_player "a player is given and asked for things"
sees blocks yh_item "one item differs from all others, with data of its own"
sees "homeward far away" "ok home is far away, player" "a plugin's command answers"
grep -q "homeward  goes home" <<< "$(echo help | "$C" -)" && echo "ok   and is in the help" || { echo "FAIL and is in the help"; bad=1; }
"$C" drive "tap g" > /dev/null; sees blocks yh_key "a plugin's key is heard"
"$C" drive "expect see Forge heat" > /dev/null; "$C" drive "on Buy it" > /dev/null; "$C" drive "click left" > /dev/null; sees blocks yh_bought "its screen opens and a press comes back with what was typed"
sees drive "ok idle 0 failed" "its panel is on screen"
sees "plugin config ya_base height" "ok 12" "a setting has its usual value"
sees "plugin config ya_base height 99" "error: height is a number in 4..40" "a value it doesn't take is refused"
sees "plugin config ya_base height 20" "ok height = 20" "and another is taken"; sees blocks ya_height_20 "the plugin hears of it"
sees plugins "yd_late v1: waiting: it needs ye_first" "a plugin waits for another"; sees "plugin config yd_late depth 7" "ok depth = 7" "a setting is taken before its plugin runs"
one ye_first ''; sees blocks yd_depth_7 "and the plugin hears of it once it does"
"$C" plugin settings ya_base > /dev/null; "$C" drive "expect see how tall" > /dev/null; "$C" drive "on fruit" > /dev/null; "$C" drive "click left" > /dev/null
sees blocks ya_fruit_off "its settings screen works"; grep -q "fruit = off" "$T/config/ya_base.conf" || { echo "FAIL settings are written down"; bad=1; }; "$C" drive "on Done" > /dev/null; "$C" drive "click left" > /dev/null
fi

if [ $part = talk ]; then
# A plugin in two files that lends code and answers calls, and one that builds on it.
mkdir -p "$T/plugins/ya_base/api" "$T/plugins/yb_user"
echo 'Mod { name: "Base" version: "1.4" about: "lends and answers" }' > "$T/plugins/ya_base/mod.blood"
wrap ya_base 'if e.is("call") && e.arg(1) == "double" { sdk.answer("${twice(e.int(2))}") }' > "$T/plugins/ya_base/main.blood"
printf 'namespace ya_base\nfn twice(n: i32) -> i32 { ya_base_api.add(n, n) }\n' > "$T/plugins/ya_base/more.blood"
printf 'namespace ya_base_api\npub fn add(a: i32, b: i32) -> i32 { a + b }\n' > "$T/plugins/ya_base/api/add.blood"
echo 'Mod { name: "User" version: "0.1" needs: ["ya_base 1.2"] }' > "$T/plugins/yb_user/mod.blood"
wrap yb_user 'if e.is("load") {
    sdk.run("defblock yb_call${sdk.call("ya_base", "double", ["21"])} \n defblock yb_api${ya_base_api.add(4, 5)}")
    let _ = sdk.get("get 3 100 3") // loads the ground there: a defvein elsewhere may just have dropped it, and unloaded ground reads as air
    sdk.run("set 3 100 3 ya_probe"); sdk.run("defblock ya_probe"); sdk.run("set 3 100 3 ya_probe")
    if sdk.block_at(3, 100, 3) == sdk.id_of("ya_probe") { sdk.run("defblock yb_sees_own_writes") }
    if sdk.get("get 3 100 3") == "ok ya_probe" { sdk.run("defblock yb_asks") }
    sdk.after(0.1, "later on")
    let _ = sdk.keep_on(sdk.of_block(3, 100, 3), "who", "ada of two\nlines"); sdk.keep("n", "7")
    if sdk.kept_on(sdk.of_block(3, 100, 3), "who") == "ada of two\nlines" && sdk.kept("n") == "7" && sdk.kept_by("yb_user", "", "n") == "7" { sdk.run("defblock yb_keeps") }
    sdk.run("set 3 100 3 air")
    sdk.run("set 5 100 5 stone"); sdk.keep_on(sdk.of_block(5, 100, 5), "new", "yes")
    let p = sdk.everyone(); sdk.run("spawn loper ~ ~ ~")
    if p.len() == 1 && sdk.creatures_near(p[0].at, 9.0).len() > 0 { sdk.run("defblock yb_looks") }
}
if e.is("timer") && e.arg(0) == "later" && e.arg(1) == "on" { sdk.run("defblock yb_timer"); if sdk.kept_on(sdk.of_block(3, 100, 3), "who") == "" { sdk.run("defblock yb_forgets") }; if sdk.kept_on(sdk.of_block(5, 100, 5), "new") == "yes" { sdk.run("defblock yb_holds") } }' > "$T/plugins/yb_user/main.blood"

# Ten thousand calls and questions, to see what one costs.
one yc_echo 'if e.is("call") { sdk.answer("") }'
one yd_calls 'if e.is("timer") { for _i in 0..10000u32 { let _ = sdk.call("yc_echo", "x", []) }; for _i in 0..10000u32 { let _ = sdk.block_at(1, 60, 1) }; sdk.run("defblock yd_done") }
if e.is("load") { sdk.after(3.0, "go") }'

sees blocks yb_call42 "a plugin calls another"
sees blocks yb_api9 "a plugin uses another's code"
sees blocks yb_sees_own_writes "a plugin reads what it just wrote"
sees blocks yb_asks "a question is answered at once"
sees blocks yb_timer "a timer rings"
sees blocks yb_keeps "text is kept for the world and for a block"
sees blocks yb_forgets "a block's text goes with the block"
sees blocks yb_holds "what a block is given just after it is placed stays"
sees blocks yb_looks "players and creatures can be seen"
printf 'namespace ya_base_api\npub fn add(a: i32, b: i32) -> i32 { a + b + 1 }\n' > "$T/plugins/ya_base/api/add.blood"
sees blocks yb_api10 "editing shared code rebuilds those who use it"
for p in plugins/*; do n=$(basename "$p" .blood); sees plugins "== $n v[0-9]*: running$" "$n runs"; done
sees blocks yd_done "ten thousand calls between plugins"
"$C" plugins cost | grep -v bad_ | sed 's/^/     /'
fi

if [ $part = edits ]; then
put 'if e.is("load") { sdk.run("defblock zz_a"); sdk.store(3, 41.0) }'; sees blocks zz_a "a new plugin goes live"
put 'if e.is("load") { sdk.run("defblock zz_b${sdk.load(3).to_i32()}") }'; sees blocks zz_b41 "an edit goes live and keeps its state"
( cd "$T/plugins"; : > zz.blood; sleep .6; wrap zz 'if e.is("load") { sdk.run("defblock zz_whole") }' > zz.blood ); sees blocks zz_whole "a file caught empty while it is saved is left alone"
put 'let x: u32 = "no"'; sees plugins "zz v4: build error" "a compile error is shown"
put 'if e.is("tick") { let v: Vec<u32> = [1]; sdk.run("say ${v[e.args.len() + 4]}") }'; sees plugins "zz v5: stopped: it trapped" "a trap stops only its plugin"
now() { perl -MTime::HiRes=time -e 'printf "%d", time * 1000'; }    # not every date knows more than seconds
s=$(now); put 'if e.is("load") { sdk.run("defblock zz_c") }'; sees blocks zz_c "a stopped plugin comes back when saved"
ms=$(($(now) - s)); echo "     edit to live: $ms ms"
fi

trap - EXIT; ends; wait $G || { echo "FAIL the game exited badly"; tail -5 "$T/log"; bad=1; }
[ $bad = 0 ] && rm -r "$T"; exit $bad
