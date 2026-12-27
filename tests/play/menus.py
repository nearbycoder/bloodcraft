#!/usr/bin/env python3
"""Goes through every menu by hand: real clicks, keys and typing, with no window.

    HANDS=pad tests/play/menus.py [...]        the same by controller alone: whatever a mouse reaches has to be reached by the pad
    HANDS=padphone tests/play/menus.py [...]   the same on a phone or tablet with a controller connected
    HANDS=touch tests/play/menus.py [...]      by fingers alone, on a computer with a touchscreen; HANDS=phone on a tablet, which writes with its own keyboard
    tests/play/menus.py [solo|friends|doors|rounds|named|asked|searches|strangers|plugins|gifts|seeds|keys|keen|wear|display|looks|pictures|sound|tunes|comfort|look|look4k|cover|inner|long|cover-inside ...]   all of them side by side, or only some

Pictures land in .build/play/menu-*/shots. Exits 1 if anything didn't happen.
"""
import os, re, shutil, socket, stat, struct, subprocess, sys, threading, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools"))
from play import Game, Lost, ROOT, patch

PORT = 26000 + os.getpid() % 3000
# An address of our own on this machine, so no other run and nobody on the real network hears us.
HERE = f"127.{40 + os.getpid() % 200}.{1 + os.getpid() // 200 % 250}.7"
SECRET = "plum-Orchard 41"
HANDS = os.environ.get("HANDS", "")
bad = []
PAD = HANDS in ("pad", "padphone")
PHONE = HANDS in ("phone", "padphone")
TOUCH = HANDS in ("phone", "touch")


def by_pad(step):
    """The same step for a controller. Writing opens the keyboard on the screen first, and Menu on it is enter."""
    if step == "click left":
        return ["button a"]
    if step == "tap escape":
        return ["button menu"]
    if step.startswith("wheel "):
        return [f"stick right 0 {-0.85 if float(step[6:]) > 0 else 0.85} 0.35"]
    return [] if step.startswith("point ") else [step]


def by_touch(step, at):
    """The same step for a finger. `at` is where the pointer was sent last, since a finger is nowhere until it lands."""
    if step.startswith("on "):
        at[:] = [f"poke {step[3:]}"]
        return []
    if step.startswith("point "):
        at[:] = step.split()[1:3]
        # On its way somewhere while it is down.
        return [f"finger 0 move {at[0]} {at[1]} 0.1"] if getattr(by_touch, "down", False) else []
    if step in ("click", "click left") and at:
        return at if len(at) == 1 else [f"finger 0 down {at[0]} {at[1]}", "wait 0.06", "finger 0 up"]
    if step == "press left":
        by_touch.down = True
        return [f"finger 0 down {at[0]} {at[1]}"]
    if step == "release left":
        by_touch.down = False
        return ["finger 0 up"]
    if step.startswith("wheel "):
        n = float(step[6:])
        x, y = at if len(at) == 2 else (0.3, 0.6)
        by = max(-0.3, min(0.3, n * 0.064))
        y = max(0.35 - min(by, 0), min(0.85 - max(by, 0), float(y)))
        return [f"swipe {x} {y:.3f} {x} {y + by:.3f} 0.2", "wait 0.6"] * (1 if abs(n) < 8 else 3)
    return [step]


class Menu(Game):
    """A game that opened on its main menu, driven the way a person would."""
    open = []
    # How dense a phone's screen is, and what its edges take.
    glass = "1"

    def __init__(self, name, **k):
        super().__init__(f"menu-{name}{os.environ.get('TAG', '')}", "--bind", HERE, *(["--touch", self.glass] if PHONE else []), menu=True, **k)
        self.finger = []
        Menu.open.append(self)
        self.sees("Settings", 20)
        if PAD:
            super().do("plug xbox; with pad; wait 0.2")

    def do(self, *steps, **k):
        if TOUCH:
            return self.do_by_touch([x.strip() for s in steps for x in s.split(";") if x.strip()], **k)
        if not PAD:
            return super().do(*steps, **k)
        # Whether the keyboard on the screen is there has to be seen on the way.
        out, fine = [], True
        for one in [x.strip() for s in steps for x in s.split(";") if x.strip()]:
            if one != "tap enter" and not one.startswith("type "):
                out += by_pad(one)
                continue
            fine = (super().do(*out, "wait 0.2", **k) if out else True) and fine
            open_now = bool(self.words("#key q"))
            out = ["button menu" if open_now else "button a"]
            if one != "tap enter":
                out = ([] if open_now else ["button a", "until 3 see #key q"]) + ["button x 0.2", one]
        return (super().do(*out, **k) if out else True) and fine

    def said(self):
        """What the game wrote by itself: without this player's own steps, and the words on the screen it was asked to list."""
        return "\n".join(l for l in self.file("log").splitlines() if not re.match(r"script|  -?\d+,-?\d+ ", l))

    def do_by_touch(self, steps, **k):
        out, fine = [], True
        for one in steps:
            # A tablet's own keyboard sends what a real one would. A computer's touchscreen gets the game's.
            if one != "tap enter" or PHONE:
                out += by_touch(one, self.finger)
                continue
            fine = (super().do(*out, "wait 0.2", **k) if out else True) and fine
            out = ["poke #key done" if self.words("#key q") else one]
        return (super().do(*out, **k) if out else True) and fine

    def quit(self):
        if self in Menu.open:
            Menu.open.remove(self)
        if self.p.poll() is None:
            super().quit()

    def check(self, ok, what):
        print("   ok" if ok else "   ! FAILED", f"{self.name}: {what}", flush=True)
        if not ok:
            bad.append(f"{self.name}: {what}")
            # What went wrong between two games may show in the other one only.
            for g in [self, *(g for g in Menu.open if g is not self)]:
                try:
                    g.do("words; shot failed")
                except (Lost, OSError):
                    pass
            raise Lost(what)

    def sees(self, text, secs=6):
        if PHONE and text == "Quit":
            text = "Servers"
        self.check(self.do(f"until {secs} see {text}"), f"sees `{text}`")

    def hides(self, text, secs=6):
        self.check(self.do(f"until {secs} hidden {text}"), f"no longer sees `{text}`")

    def press(self, *texts):
        for t in texts:
            if PAD:
                # Going back from the keyboard on the screen is how one gets out of a question, too.
                super().do("wait 0.3")
                if self.words("#key q"):
                    super().do("button b; wait 0.3")
                    if t == "Cancel":
                        self.hides("Cancel")
                        continue
            # On a phone or tablet a page of the pause menu has the screen to itself, and the others are behind Back. What a
            # low screen has no room for comes by scrolling.
            if PHONE and not self.words(t):
                if t in ("Players", "Character", "World rules", "How to play", "Settings", "Friends", "Plugins", "Texture packs", "Save and leave", "Save and quit", "Leave"):
                    super().do("on Back; button a; wait 0.2" if PAD else "poke Back; wait 0.2")
                elif not t.startswith("#"):
                    self.find(t)
            # A line to write in is left by going to another one; choosing that would open its keyboard.
            self.check(self.do(f"wait 0.1; on {t}; wait 0.15" if PAD and t.startswith("#") and t[1:] in ("name", "seed") else f"wait 0.1; on {t}; click left; wait 0.15"), f"presses `{t}`")

    def ends(self, text):
        """Presses something that quits the game. A phone has no such thing: one leaves for another app."""
        if PHONE:
            if text == "Save and quit":
                self.press("Save and leave")
                self.sees("Continue", 10)
            self.quit()
            return
        try:
            self.do(f"wait 0.1; on {text}; click left; wait 0.15")
        except (Lost, OSError):
            pass
        self.check(self.p.wait(20) == 0, f"`{text}` quits")

    def write(self, field, text):
        """Clicks a box by what is in it, or by its hint, and replaces what it holds."""
        if PAD:
            # Erasing goes on while the button is held.
            super().do("wait 0.3")
            free = bool(self.words("#key q"))
            self.check(super().do("wait 0.1" if free else f"on {field}; button a; until 3 see #key q", "button x 3", f"type {text}", "wait 0.1" if free else "button menu", "wait 0.1", limit=240), f"writes in `{field}`")
            return
        if TOUCH and not PHONE:
            super().do("wait 0.3")
            free = bool(self.words("#key q"))
            self.check(super().do("wait 0.1" if free else f"poke {field}; until 3 see #key q; wait 0.3", "rest #key wipe 3; wait 0.1", f"type {text}", "wait 0.1" if free else "poke #key done", "wait 0.1"), f"writes in `{field}`")
            return
        self.press(field)
        if PHONE:
            self.do(*["tap backspace"] * 40)
        self.do("wait 0.05" if PHONE else "hold ctrl; tap a; free ctrl; wait 0.05", f"type {text}", "wait 0.1")

    def called(self):
        """Asked what to be called: takes the name that is offered, and answers it."""
        self.sees("What should others call you?")
        k = self.offered()
        self.press("Use this name")
        return k

    def offered(self):
        before = len(self.file("log"))
        self.do("wait 0.2; words")
        k = re.findall(r"Others will see (\w+)\.", self.file("log")[before:])
        self.check(len(set(k)) == 1 and k[0] not in ("player", "traveler"), "a name is suggested")
        return k[0]

    def seeks(self, hint, word, stays, goes, shot):
        """Searches for something, then empties the box with the cross at its end."""
        self.sees(goes)
        self.write(hint, word)
        self.sees(stays)
        self.hides(goes)
        self.shot(shot)
        self.clear()
        if PAD:
            # The cross stands inside the box, so a controller wipes the words instead.
            Game.do(self, f"on {word}; button a; until 3 see #key q; button x 3; button menu; wait 0.2")
        else:
            self.press("#clear")
        self.sees(hint)
        self.sees(goes)

    def inside(self):
        """Waits for the ground to arrive after the server has let us in."""
        self.hides("Add a server", 15)
        self.do("wait 0.3")

    def clear(self):
        self.check(self.do("wait 0.1; expect clear"), "no text overlaps")

    def file(self, path):
        try:
            return open(f"{self.home}/{path}").read()
        except FileNotFoundError:
            return ""

    def plugged(self, want, what, secs):
        """Waits for the game's own report on plugins to say something."""
        end = time.time() + secs
        while want not in self.cmd("plugins") and time.time() < end:
            time.sleep(0.2)
        self.check(want in self.cmd("plugins"), what)

    def private(self, path):
        self.check(stat.S_IMODE(os.stat(f"{self.home}/{path}").st_mode) == 0o600, f"only the player can read {path}")

    def find(self, text, x=0.2, y=0.5):
        """Turns the wheel until `text` is on the screen, as a person does with a page longer than its window."""
        for _ in range(12):
            before = len(self.file("log"))
            self.do("wait 0.1; words")
            if any(l.split(" ", 3)[-1].startswith(text) for l in self.file("log")[before:].splitlines() if l.startswith("  ")):
                return
            self.do(f"point {x} {y}; wheel -2; wait 0.1")
        self.check(False, f"finds `{text}` further down")

    def new_world(self, name, creative=False, seed="", shared=False):
        self.press("New world" if not self.file("settings") or self.fresh_menu else "Worlds")
        if not self.fresh_menu:
            self.press("New world")
        self.fresh_menu = False
        self.sees("Make it and play" if PHONE else "You start here")
        self.write("#name", name)
        if creative:
            self.press("Creative")
        if seed:
            self.write("#seed", seed)
        if shared:
            self.press("Who can play")
            self.find("Friends on my network")
            self.press("Friends on my network")

    fresh_menu = True


def solo():
    """Make worlds, change one, delete one, settings and keys, all kept after quitting."""
    with Menu("solo") as g:
        g.new_world("Red Hollow", seed="77")
        g.sees("A world stays the way it is made")
        g.check(g.lively("new", 100, 130, 330, 225), "survival is shown by a picture")
        g.check(g.lively("new", 100, 365, 330, 400), "and the land by a map")
        g.clear()
        g.press("Make it and play")
        g.do("wait 2")
        g.check("mode=survival" in g.cmd("pos"), "the world is survival")
        g.check("77" in open(f"{g.home}/worlds/red_hollow.card").read(), "seed 77 was kept")
        spot = g.pos()
        g.do("tap escape; wait 0.2")
        g.sees("Survival, day 1")
        g.shot("pause")
        g.clear()
        for page, words in [("Players", "owner, hosting, you"), ("Character", "Ready-made" if PHONE else "Worlds use it"), ("World rules", "Difficulty"), ("How to play", "Break something" if TOUCH else "Dig and strike"), ("Settings", "How far a swipe turns" if PHONE or TOUCH else "Mouse speed"), ("Friends", "Who can play")]:
            g.press(page)
            if page != "World rules":
                g.sees(words)
            g.shot("pause-" + page.split()[0].lower())
            g.clear()
        g.press("Save and leave")
        g.sees("Continue", 10)
        g.press("Worlds")
        g.sees("Red Hollow")
        g.sees("Only you can play here. Under 0.1 MB, no backups yet.")
        g.check(os.path.exists(f"{g.home}/worlds/red_hollow.png"), "a picture was taken of where it was left")
        g.press("Rename")
        g.write("#text", "Quiet Hollow")
        g.do("tap enter; wait 0.2")
        g.sees("Quiet Hollow")
        g.press("Who can play", "Friends on my network")
        g.find("Nobody needs one")
        g.write("Nobody needs one", SECRET)
        g.shot("doors")
        g.clear()
        g.press("Save changes")
        g.sees("Quiet Hollow")
        g.sees("Saved. It opens this way from now on.")
        g.private("worlds/red_hollow.card")
        g.check(SECRET in g.file("worlds/red_hollow.card"), "the card remembers the password")
        g.press("Back")
        g.new_world("Sky Yard", creative=True)
        g.press("Make it and play")
        g.do("wait 2")
        g.check("mode=creative" in g.cmd("pos"), "the second world is creative")
        g.do("tap escape; wait 0.2")
        g.sees("Creative, day 1")
        g.press("Save and leave")
        g.sees("Continue", 10)
        g.press("Worlds")
        g.check(g.lively("worlds", 470, 150, 1020, 300), "the picture of a world shows the place")
        g.clear()
        # A copy, a backup and the world made from it are worlds of their own.
        g.press("Copy")
        g.do("tap enter; wait 0.3")
        g.sees("Sky Yard copy")
        g.press("Back up")
        g.sees("Backed up as it is now")
        g.press("Delete")
        g.sees("Delete Sky Yard copy?")
        g.shot("delete")
        g.press("Cancel", "Delete", "Delete it")
        g.sees("Sky Yard copy is under Recently deleted.")
        g.sees("2 worlds on this computer")
        g.press("Recently deleted (1)")
        g.sees("Kept for 7 days")
        g.shot("deleted")
        g.press("Bring back")
        g.sees("Sky Yard copy is back.")
        g.sees("3 worlds on this computer")
        g.press("Delete", "Delete it")
        g.sees("2 worlds on this computer")
        g.press("Delete")
        g.sees("Delete Sky Yard?")
        g.press("Delete it")
        g.sees("Sky Yard is under Recently deleted.")
        g.check(not os.path.exists(f"{g.home}/worlds/sky_yard.blood-world"), "its save is gone")
        g.check(os.path.exists(f"{g.home}/worlds/red_hollow.blood-world"), "the other save is still there")
        g.press("Back", "Settings", "Keys", "Q")
        g.sees("Press a key")
        g.do("tap z; wait 0.1")
        g.sees("Z")
        g.press("Play")
        g.write("player", "Wren")
        g.press("Back")
        g.ends("Quit")
        g.check("toss" in g.file("settings") and "Wren" in g.file("settings"), "settings were written")
    with Menu("solo", keep=True) as g:
        g.press("Continue")
        g.do("wait 2")
        g.do("run give ribwood 3; wait 0.3")
        had = g.cmd("query player")
        g.do("tap q; wait 0.4")
        g.check('"ribwood"' in had and bag(g) == bag(None, had), "Q no longer drops anything")
        g.do("tap z")
        # On a busy machine it may take a moment to leave the hand.
        end = time.time() + 5
        while bag(g) == bag(None, had) and time.time() < end:
            time.sleep(0.05)
        g.check(bag(g) != bag(None, had), "Z drops what is held")
        g.check("wren" in g.cmd("who"), "the name was kept")
        x, y, z = g.pos()
        g.check(abs(x - spot[0]) < 3 and abs(z - spot[2]) < 3, "Continue goes back to the same spot")
        g.do("tap escape; wait 0.2")
        g.sees("Quiet Hollow")
        card = g.file("worlds/red_hollow.card")
        g.check(SECRET not in card and "locked yes" in card, "the card forgot the password once the world had it")
        g.ends("Save and quit")
        g.check(SECRET not in g.file("log"), "the password is in no log")


def friends():
    """Host with a password on another port; join wrongly, then rightly; kick, ban; change it all while playing."""
    with Menu("host") as h, Menu("guest") as g:
        h.new_world("Den", creative=True, shared=True)
        h.find("Nobody needs one")
        h.write("Nobody needs one", SECRET)
        h.hides(SECRET)
        h.press("Show")
        h.sees(SECRET)
        h.press("Hide")
        h.find("Advanced")
        h.press("Advanced")
        h.find("25077")
        h.write(str(25077), str(PORT))
        h.shot("host-new")
        h.clear()
        h.press("Make it and play")
        h.called()
        h.do("wait 1")
        g.press("Settings")
        g.write("player", "Moth")
        g.press("Back", "Servers", "Add a server")
        g.write("192.168.1.20", f"{HERE}:{PORT + 1}")
        g.press("Save and join")
        g.sees("Nobody answered", 14)
        g.shot("nobody")
        g.clear()
        g.press("Close")
        # The other game calls out on the local network.
        g.sees("Den", 6)
        g.shot("nearby")
        g.clear()
        g.press("Edit")
        g.write(HERE, f"{HERE}:{PORT}")
        g.write("Optional.", "The Den")
        g.shot("edit")
        g.clear()
        g.press("Save and join")
        g.sees("Den asks for a password", 10)
        g.shot("password")
        g.clear()
        g.do("type wrong one; wait 0.1; tap enter")
        g.sees("wasn't right", 10)
        g.do(f"type {SECRET}; wait 0.1; tap enter")
        g.hides("Servers", 10)
        h.check(h.do("until 10 who = moth"), "the guest came in")
        g.private("places")
        h.do("tap escape; wait 0.2")
        h.press("Players")
        h.sees("moth")
        h.shot("players")
        h.clear()
        g.inside()
        g.do("tap escape; wait 0.2")
        g.sees("Creative, day 1")
        g.hides("Friends")
        g.press("World rules")
        g.sees("Only operators and above")
        g.shot("guest-rules")
        g.clear()
        g.press("Players")
        g.sees("You are a guest here")
        g.hides("Kick")
        g.shot("guest-players")
        g.clear()
        h.press("Change role", "Operator")
        h.shot("role")
        h.clear()
        h.press("Give this role")
        g.sees("You are an operator here")
        g.hides("Change role")
        h.press("Change role", "Admin")
        h.sees("Admins can add plugins and change anything")
        h.shot("role-admin")
        h.press("Give this role")
        g.sees("You are an admin here")
        # A wrong code changes nothing, and says so.
        g.press("I run this server")
        g.do("type AAAAAAA-BBBBBBB; wait 0.1; tap enter")
        g.sees("not the code")
        g.shot("claim")
        g.clear()
        g.press("Cancel")
        h.press("Change role", "Guest", "Give this role")
        g.sees("You are a guest here")
        # The buttons are gone, and the server would refuse anyway.
        g.check("only" in g.do_ask("ban x").lower(), "the server refuses a guest who asks anyway")
        for q in (h, g):
            said = q.said()
            q.check(SECRET not in said and "new words" not in said, "no password is in the log")


def doors():
    """Kick, ban and forgive; close, open and change the password while playing; join from the list of worlds nearby."""
    with Menu("keeper") as h, Menu("caller") as g:
        h.new_world("Den", creative=True, shared=True)
        h.find("Nobody needs one")
        h.write("Nobody needs one", SECRET)
        h.find("Advanced")
        h.press("Advanced")
        h.find("25077")
        h.write(str(25077), str(PORT))
        h.press("Make it and play")
        h.called()
        h.do("wait 1; tap escape; wait 0.2")
        h.press("Players")
        g.press("Settings")
        g.write("player", "Moth")
        g.press("Back", "Servers", "Add a server")
        g.write("192.168.1.20", f"{HERE}:{PORT}")
        g.write("Optional.", "The Den")
        g.press("Save and join")
        g.sees("asks for a password", 10)
        g.do(f"type {SECRET}; wait 0.1; tap enter")
        h.check(h.do("until 10 who = moth"), "the guest came in")
        h.press("Kick")
        g.sees("You were asked to leave", 10)
        g.shot("kicked")
        g.press("Close", "Servers")
        g.row_press("The Den", "Join")
        g.hides("Servers", 10)
        h.check(h.do("until 10 who = moth"), "comes back with the remembered password")
        g.inside()
        h.press("Ban")
        h.sees("Ban moth?")
        h.shot("ban")
        h.press("Cancel", "Ban")
        h.press_last("Ban")
        g.sees("You can't come in here", 10)
        g.press("Close", "Servers")
        g.row_press("The Den", "Join")
        g.sees("You were banned", 10)
        g.shot("banned")
        g.press("Close")
        h.press("Let back in")
        h.hides("Let back in")
        g.row_press("The Den", "Join")
        h.check(h.do("until 10 who = moth"), "comes back after the ban is lifted")
        g.inside()
        # Closing and opening again without leaving.
        h.press("Friends", "Just me")
        h.sees("will be sent home")
        h.press("Close the world")
        g.sees("The world was closed", 10)
        g.press("Close")
        h.press("Friends on my network", "Open the world")
        h.sees("join with this address")
        h.shot("open")
        h.clear()
        h.write("Keep the one it has", "new words")
        h.press("Save changes")
        g.press("Servers")
        g.row_press("The Den", "Join")
        g.sees("asks for a password", 10)
        g.do("type new words; wait 0.1; tap enter")
        h.check(h.do("until 10 who = moth"), "the new password works")
        g.inside()
        g.do("tap escape; wait 0.2")
        g.press("Leave")
        g.sees("Quit", 10)
        g.press("Servers", "Edit", "Remove")
        g.sees("None saved yet")
        # Straight from what was heard, without typing any address.
        g.sees("Den", 6)
        g.row_press("Den", "Join")
        g.sees("asks for a password", 10)
        g.do("type new words; wait 0.1; tap enter")
        h.check(h.do("until 10 who = moth"), "joins from the list of worlds nearby")
        h.press("Remove", "Save changes")
        h.hides("Remove")
        g.inside()
        g.do("tap escape; wait 0.2")
        g.press("Leave")
        g.sees("Quit", 10)
        g.press("Servers", "Edit")
        g.press_last("Remove")
        g.sees("None saved yet")
        g.sees("Den", 6)
        g.row_press("Den", "Join")
        h.check(h.do("until 10 who = moth"), "no password is asked for once it is removed")
        for q in (h, g):
            said = q.said()
            q.check(SECRET not in said and "new words" not in said, "no password is in the log")


def searches():
    """The boxes that search world rules and worlds; the one for what a world adds is in `gifts`."""
    with Menu("searches") as g:
        g.new_world("Red Hollow", seed="9")
        g.press("Make it and play")
        g.do("wait 1; tap escape; wait 0.3")
        g.press("World rules")
        g.seeks("Search rules", "weather", "Weather changes by itself", "Difficulty", "rules")
        g.press("Save and leave")
        g.sees("Continue", 10)
        at = f"{g.home}/worlds/red_hollow"
        card = open(f"{at}.card").read()
        for k, name in enumerate(["Marrow Reach", "Ember Vale", "Quiet Orchard", "Low Table", "Rime Watch", "Gold Bend", "Salt Harbor"]):
            shutil.copy2(f"{at}.blood-world", f"{g.home}/worlds/w{k}.blood-world")
            with open(f"{g.home}/worlds/w{k}.card", "w") as f:
                f.write(card.replace("Red Hollow", name))
        # The list is read again when the menu opens.
        g.press("Continue")
        g.do("wait 1; tap escape; wait 0.3")
        g.press("Save and leave")
        g.sees("Continue", 10)
        g.press("Worlds")
        g.seeks("Search by name", "salt", "Salt Harbor", "Quiet Orchard", "worlds")


def named():
    """Asked for a name once, the first time others will see it: on hosting while playing, on opening a world, on joining."""
    with Menu("named-host") as h, Menu("named-guest") as g:
        # Alone there is nobody to be called anything by.
        h.new_world("Den", creative=True)
        h.press("Make it and play")
        h.check(h.do("until 20 who = player"), "a world for one asks nothing")
        h.do("tap escape; wait 0.3")
        h.press("Friends", "Friends on my network")
        h.find("Advanced")
        h.press("Advanced")
        h.find("25077")
        h.write("25077", str(PORT))
        if HANDS:
            h.find("Open the world")
            h.press("Open the world")
        else:
            # By the keyboard: the Enter that brings the question doesn't answer it as well.
            h.do("tap tab; wait 0.1; tap enter; wait 0.3")
        h.sees("What should others call you?")
        host = h.offered()
        h.shot("name-host")
        h.clear()
        # Thinking better of it opens nothing.
        h.press("Cancel")
        h.hides("What should others")
        h.sees("Open the world")
        h.press("Open the world")
        h.sees("What should others call you?")
        host = h.offered()
        if HANDS in ("", "pad"):
            h.do("button a" if HANDS else "tap enter")
        else:
            h.press("Use this name")
        # On a low screen a controller's page stays where its focus is, further down than the news.
        h.sees("join with this address" if PAD and PHONE else "Friends can join now")
        h.check(host in h.cmd("who"), "one press takes it, and the world knows it at once")
        h.check(f"name {host}\n" in h.file("settings"), "and it is kept")
        # Joining: the other one writes a name instead, and gets it wrong first.
        g.press("Servers", "Add a server")
        g.write("192.168.1.20", f"{HERE}:{PORT}")
        g.press("Save and join")
        g.sees("What should others call you?")
        g.offered()
        g.shot("name-guest")
        g.clear()
        if not HANDS:
            g.do("tap backspace; wait 0.1")
            g.press("Use this name")
            g.sees("Write a name first")
            g.shot("name-empty")
            g.clear()
        if PAD:
            # Reaching the line brings the keyboard, which then stands where the line was.
            Game.do(g, "on #text; wait 0.5")
        g.write("#text", "Mara Vale")
        # Done on a keyboard on the screen answers the question by itself.
        if PAD:
            Game.do(g, "button menu; wait 0.2")
        elif HANDS != "touch":
            g.sees("Others will see maravale")
            g.press("Use this name")
        h.check(h.do("until 15 who = maravale"), "the guest comes in by the name they wrote")
        g.inside()
        g.do("tap escape; wait 0.3")
        g.press("Leave")
        g.sees("Quit", 10)
        g.press("Servers")
        g.row_press(f"{HERE}:{PORT}", "Join")
        g.inside()
        g.hides("What should others")
        h.check(h.do("until 15 who = maravale"), "and is asked no more")
        # It can be changed where the Character is. A phone has no agent to describe one to, and so not this page of it.
        if not PHONE:
            h.do("tap escape; wait 0.2")
            h.press("Character")
            h.sees("What others call you")
            h.sees(host)
            h.shot("name-character")
    with Menu("named-new") as g:
        g.new_world("Hall", shared=True)
        g.press("Make it and play")
        g.sees("What should others call you?")
        g.press("Cancel")
        g.hides("What should others")
        g.check(os.listdir(f"{g.home}/worlds") == [], "a world that wasn't opened leaves nothing behind")
        g.sees("Hall")
        g.press("Make it and play")
        k = g.called()
        g.check(g.do(f"until 20 who = {k}"), "a world that opens to friends begins under the name")


def greeters():
    """Servers of another kind: `serve(answer)` starts one that says the same to everybody, and gives its port. The list
    it takes grows by one for every caller. And what a server of the next version says."""
    def serve(answer, calls=None):
        l = socket.create_server(("127.0.0.1", 0))

        def run():
            while True:
                try:
                    c, _ = l.accept()
                except OSError:
                    return
                if calls is not None:
                    calls.append(time.time())
                c.sendall(answer)
                time.sleep(2 if calls is None else 0.3)
                c.close()
        threading.Thread(target=run, daemon=True).start()
        return l.getsockname()[1]

    def const(name):
        return int(re.search(rf"const {name}: \w+ = (0x[0-9a-f]+|\d+)", source)[1], 0)
    source = "".join(open(f"{ROOT}/core/{f}").read() for f in os.listdir(f"{ROOT}/core") if f.endswith(".blood"))

    def frame(kind, body):
        body = bytes([kind]) + body
        return struct.pack("<I", len(body)) + body

    return serve, frame(const("GREETING"), struct.pack("<II", const("MAGIC"), const("PROTOCOL") + 1) + bytes(60))


def asked():
    """The Servers page asks each server how it is: open and locked, another version, and gone."""
    serve, other = greeters()
    calls = []
    with socket.socket() as q:
        q.bind(("127.0.0.1", 0))
        shut = q.getsockname()[1]
    with Menu("asked-host") as h, Menu("asked") as g:
        h.new_world("Den", creative=True, shared=True)
        h.find("Nobody needs one")
        h.write("Nobody needs one", SECRET)
        h.find("Advanced")
        h.press("Advanced")
        h.find("25077")
        h.write("25077", str(PORT))
        h.press("Make it and play")
        host = h.called()
        h.check(h.do(f"until 20 who = {host}"), "the world is open")
        g.press("Servers")

        def add(address, name):
            g.press("Add a server")
            g.write("192.168.1.20", address)
            g.write("Optional.", name)
            g.press_last("Save")
            g.sees(name)
        add(f"{HERE}:{PORT}", "Ada's place")
        g.sees("1 of", 12)
        g.sees("Creative, ")
        g.check("ok" in h.cmd("who") and len(h.cmd("who").split()) == len(["ok", host]), "nobody came in by being asked")
        g.check(h.file("log").count(" joined.") <= 1, "and nobody was announced")
        add(f"127.0.0.1:{serve(other, calls)}", "Tomorrow's")
        g.sees("A different version", 12)
        add(f"127.0.0.1:{shut}", "Quiet Hall")
        g.sees("Not answering", 12)
        g.clear()
        g.shot("asked")
        g.check(not g.file("known_servers"), "no key is kept for a server that was only asked")
        # Not more than every few seconds, and not at all behind another page.
        began, n = time.time(), len(calls)
        g.do("wait 9")
        g.check(1 <= len(calls) - n <= 1 + (time.time() - began) / 8, "it asks again, but only every few seconds")
        g.press("Back")
        n = len(calls)
        g.do("wait 9")
        g.check(len(calls) == n, "nobody is asked while the page is closed")
        g.press("Servers")
        # What was heard before stands there at once, and the world that closes says nothing any more.
        g.sees("1 of")
        h.do("tap escape; wait 0.3")
        h.press("Save and leave")
        g.hides("1 of", 14)
        g.clear()
        g.shot("closed")


def strangers():
    """Servers that turn people away: another version, one that isn't Bloodcraft."""
    serve, other = greeters()
    with Menu("strangers") as g:
        g.press("Servers")
        for k, (said, answer) in enumerate([("A different version", other), ("or isn't a Bloodcraft", b"HTTP/1.1 400 Bad Request\r\n\r\n" * 4)]):
            g.press("Add a server")
            g.write("192.168.1.20", f"127.0.0.1:{serve(answer)}")
            g.press("Save and join")
            if not k:
                g.called()
            g.sees(said, 14)
            g.shot(f"no-{k}")
            g.clear()
            g.press("Close")
        g.clear()
        # An address that never answers can be given up on.
        g.press("Add a server")
        g.write("192.168.1.20", "10.255.255.1")
        g.press("Save and join")
        g.sees("Looking for")
        g.press("Cancel")
        g.hides("Looking for")


def plugins():
    """What plugins say about themselves, one that doesn't build, and turning one off and on while playing."""
    with Menu("plugins") as g:
        g.press("Plugins")
        g.sees("No plugins yet")
        g.clear()
        for name, text in [("springs", open(f"{ROOT}/plugins/springs.blood").read()), ("crooked", "/// Never quite right.\nnamespace crooked\n\nfn hm() -> i32 { oops }\n\npub fn on_event(e: sdk.Event) needs { sdk.Game } {}\n")]:
            with open(f"{g.home}/plugins/{name}.blood", "w") as f:
                f.write(text)
        g.sees("Spring blocks that throw you into the air. The smallest useful plugin.")
        g.sees("1 block")
        g.clear()
        g.press("Back")
        g.new_world("Bench")
        g.press("Make it and play")
        g.do("wait 1")
        g.plugged("crooked v1: build error", "one doesn't build", 40)
        g.plugged("springs v1: running", "the other runs", 40)
        g.do("tap escape; wait 0.3")
        g.sees("1 not working")
        g.press("Plugins")
        g.sees("Doesn't build")
        g.sees("crooked.blood, line 4")
        g.sees("Running")
        g.shot("plugins")
        g.clear()
        g.press("#plug/springs")
        g.plugged("ok 1 plugins", "turned off, it is gone from the world", 10)
        g.sees("Off")
        g.press("#plug/springs")
        g.plugged("springs v1: running", "and back on", 40)
        g.press("Make one with a companion")
        g.sees("What should it do?")
        g.clear()
        g.press("Cancel")


def keen():
    """Nothing typed or pressed on New world is lost while the land behind it changes."""
    if PAD:
        print("   nobody writes a letter a frame by controller")
        return
    with Menu("keen") as g:
        g.press("New world")
        g.sees("You start here")
        for n in range(6):
            g.write("#name", "Fast")
            # A letter on every frame, from just before the new land comes into view until after.
            text = "abcdefghijklmnopqrstuvwxyz0123456789"
            g.do("; ".join(["on Surprise me", "click", "on #name", "click", *(f"type {l}" for l in text)]))
            g.sees("Fast" + text)
            g.do("wait 0.6")


def gifts():
    """A guest sees what a world adds once inside."""
    with Menu("giver") as h, Menu("taker") as g:
        with open(f"{h.home}/plugins/springs.blood", "w") as f:
            f.write(open(f"{ROOT}/plugins/springs.blood").read())
        h.new_world("Yard", creative=True, shared=True)
        h.find("Advanced")
        h.press("Advanced")
        h.find("25077")
        h.write(str(25077), str(PORT))
        h.press("Make it and play")
        h.called()
        h.do("wait 1")
        h.plugged("springs v1: running", "the host's plugin runs", 40)
        # A name to go by, right where it starts to matter.
        g.press("Servers")
        g.write("#myname", "mara")
        g.press("Add a server")
        g.write("192.168.1.20", f"{HERE}:{PORT}")
        g.press_last("Save")
        g.row_press(f"{HERE}:{PORT}", "Join")
        g.inside()
        h.do("tap escape; wait 0.3")
        h.press("Players")
        h.sees("mara")
        h.do("tap escape; wait 0.2; tap escape; wait 0.2")
        g.do("tap escape; wait 0.3")
        # Added by its address alone, and called by its own name once inside.
        g.sees("Yard")
        # A guest is shown the seed only once the host shares it.
        g.hides("Seed")
        h.cmd("rule share_seed on")
        g.sees(f"Seed {h.cmd('seed').split()[1]}")
        h.cmd("rule share_seed off")
        g.hides("Seed")
        g.hides(f"{HERE}:{PORT}")
        g.hides("Plugins")
        g.press("What it adds")
        g.sees("Plugins of this world add 1 block.")
        g.sees("spring")
        g.shot("gifts")
        g.clear()
        # With many of them there is a box to search in, and a cross in it to clear it.
        for k in range(26):
            h.cmd(f"defblock lamp{'abcdefghijklmnopqrstuvwxyz'[k]} paint=glow base=1f8f7a accent=a8fff0 glow=9 hard=0.5")
        g.sees("Plugins of this world add 27 blocks", 10)
        g.seeks("Search by name", "spring", "Spring", "Lampb", "gifts-search")
        g.press("Leave")
        g.sees("Quit", 10)
        g.press("Servers")
        g.sees("Yard")
        g.sees(f"{HERE}:{PORT}")
        g.clear()
        # What a first visit is worth is said before it. This computer's own addresses are never new,
        # so the host goes by its address as one number. What comes of it later is in `keys`.
        g.press("Add a server")
        g.write("192.168.1.20", f"{int.from_bytes(socket.inet_aton(HERE), 'big')}:{PORT}")
        g.write("Optional. Its own name is used otherwise.", "Cedar")
        g.sees("nobody can tell whether")
        g.shot("first-visit")
        g.clear()


def keys():
    """A real server is set up anew under the same address: every way in from the menus notices."""
    def serve(new):
        if new and os.path.exists(f"{ROOT}/.build/play/menu-keys-host/server.key"):
            os.remove(f"{ROOT}/.build/play/menu-keys-host/server.key")
        h = Game("menu-keys-host", "--server", "--bind", HERE, "--port", str(PORT + 1), "--world", "yard", keep=True)
        shown = re.search(r"[0-9a-f]{64}", h.cmd("host key"))[0]
        return h, open(f"{h.home}/server.key", "rb").read(), shown

    def stop(h):
        h.p.terminate()
        h.p.wait(20)

    def out(g):
        g.do("tap escape; wait 0.3")
        g.press("Leave")
        g.sees("Quit", 10)
        g.press("Servers")

    def in_hall(h, who):
        end = time.time() + 15
        while who not in h.cmd("who") and time.time() < end:
            time.sleep(0.2)
        return who in h.cmd("who")

    shutil.rmtree(f"{ROOT}/.build/play/menu-keys-host", ignore_errors=True)
    h, first, k1 = serve(False)
    try:
        with Menu("keys") as g:
            def known():
                return g.file("known_servers").split()
            g.press("Servers")
            g.write("#myname", "mara")
            g.press("Add a server")
            # No key is kept for this computer's own addresses, so the host goes by its address as one number.
            g.write("192.168.1.20", f"{int.from_bytes(socket.inet_aton(HERE), 'big')}:{PORT + 1}")
            g.write("Optional. Its own name is used otherwise.", "Cedar")
            g.press("Save and join")
            g.inside()
            g.check(in_hall(h, "mara"), "the first join goes through")
            g.check(known()[1:] == [k1], "the first join from the menu keeps the server's key")
            g.private("known_servers")
            out(g)
            # The same key again: no question asked.
            stop(h)
            h, same, k = serve(False)
            g.check(same == first and k == k1, "a server that starts again keeps its key")
            g.row_press("Cedar", "Join")
            g.inside()
            g.check(in_hall(h, "mara"), "and is joined again without a question")
            # Gone without a goodbye while someone is inside, and set up anew: finding the world again
            # by itself may not trust it either.
            h.p.kill()
            h.p.wait(20)
            h, second, k2 = serve(True)
            g.check(second != first and k2 != k1, "the server's key has changed")
            g.sees("This may be someone else", 40)
            g.shot("changed-inside")
            g.check("mara" not in h.cmd("who"), "nobody walks back in by themselves")
            g.press("Close")
            g.check(known()[1:] == [k1], "nor is the new key kept")
            g.press("Servers")
            # The page asks the changed server how it is, and that is no reason to know it any better.
            g.sees("playing", 12)
            g.check(known()[1:] == [k1], "looking at a server changes nothing about its key")
            g.row_press("Cedar", "Join")
            g.sees("This may be someone else", 14)
            for half in (k2[:32], k2[32:]):
                g.sees(" ".join(half[i:i + 8] for i in range(0, 32, 8)))
            g.shot("changed")
            g.clear()
            g.press("Close")
            g.check(known()[1:] == [k1] and "mara" not in h.cmd("who"), "closing the warning trusts nobody")
            g.row_press("Cedar", "Join")
            g.sees("This may be someone else", 14)
            g.press("Trust the new key")
            g.inside()
            g.check(in_hall(h, "mara"), "trusting it lets the player in")
            g.check(known()[-1] == k2, "and keeps the new key")
            out(g)
            g.row_press("Cedar", "Join")
            g.inside()
            g.check(in_hall(h, "mara"), "after that it is asked no more")
    finally:
        stop(h)


def land(g, like=None, other=None):
    """The map as it is once it has been painted, which takes a busy machine a while."""
    end = time.time() + 30
    while True:
        g.do("wait 0.3; shot map")
        q = patch(f"{g.home}/shots/map.png", 100, 345, 330, 440)
        # Bare paper is one tone; a whole row of it is still to be painted.
        done = max(q.count(k) for k in range(10, 22)) < 230
        if (done and (q == like if like else q != other)) or time.time() > end:
            return q


def seeds():
    """The same words give the same land wherever they are typed, and the seed is in sight to type."""
    with Menu("seeda") as a, Menu("seedb") as b:
        for g in (a, b):
            g.press("New world")
            g.sees("You start here")
        x, y = a.words("#seed")[0]
        a.check(300 < y and y + 34 < 576, f"the seed is in sight without scrolling, at {y}")
        a.clear()
        a.write("#seed", "old oak")
        b.write("#seed", "old oak")
        one = land(a)
        a.shot("seed")
        b.check(land(b, like=one) == one, "the same words give the same map in another game")
        b.write("#seed", "old oaks")
        b.check(land(b, other=one) != one, "and other words another")
        # The keyboard on the screen has Latin letters only, and a controller presses each by itself.
        for odd in ("0", "-5", "99999999999999999999", *(["tall trees " * 6] if PAD else ["tall trees " * 60, "赤い森", "червоний ліс"])):
            b.write("#seed", odd)
            if len(odd) > 100:
                b.shot("seed-long")
            # Text slides under the edge while it is edited; at rest it is cut short.
            b.press("#name")
            b.sees("You start here")
            b.clear()
        a.press("Surprise me")
        a.hides("old oak")
        # What is unfolded comes into sight.
        a.press("Who can play")
        a.do("wait 0.4")
        a.check(all(q[1] < 570 for q in a.words("Friends on my network")[:1]) and a.words("Friends on my network"), "who can play is in sight once unfolded")
        a.shot("unfolded")
        a.clear()


def sown():
    """A world's seed can be read while playing and on Worlds, and brings the same land again from there and from the command line."""
    with Menu("sown") as g:
        g.press("New world")
        g.sees("You start here")
        g.write("#seed", "old oak")
        g.write("#name", "Oak")
        one = land(g)
        g.press("Make it and play")
        g.do("wait 1")
        n = g.cmd("seed").split()[1]
        g.do("tap escape; wait 0.2")
        g.sees(f"Seed {n}")
        g.shot("seed-pause")
        g.clear()
        g.press("Save and leave")
        g.sees("Continue", 10)
        g.press("Worlds")
        g.sees(f"Seed {n}")
        g.shot("seed-worlds")
        g.clear()
        g.press("New world with this seed")
        g.sees("You start here")
        g.sees(n)
        g.check(land(g, like=one) == one, "a world begun with that number lies on the same land")
        with Game("seedc", "--seed", "old oak") as c:
            g.check(c.cmd("seed").strip() == f"ok {n}", "--seed takes the same words")


def rounds():
    """Menu to world and back many times in one process: nothing left over, nothing leaking."""
    with Menu("rounds") as g:
        g.new_world("One", seed="5")
        g.press("Make it and play")
        g.do("wait 1; run give lampbean 7; run rule difficulty harsh")
        g.do("tap escape; wait 0.1")
        g.press("Save and leave")
        g.sees("Continue", 10)
        g.new_world("Two", creative=True, seed="6")
        g.press("Make it and play")
        g.do("wait 1; tap escape; wait 0.1")
        g.press("Save and leave")
        g.sees("Continue", 10)
        rss = []
        n = int(os.environ.get("ROUNDS", "8"))
        for k in range(n):
            one = k % 2 == 0
            g.press("Worlds")
            # Whichever was played last is listed first.
            g.do("wait 0.1; on One; wait 0.1" if one else "wait 0.1; on Two; wait 0.1")
            g.play_row("One" if one else "Two")
            g.do("wait 0.7")
            s, inv = g.cmd("pos"), g.cmd("query player", "rule")
            g.check(("mode=survival" if one else "mode=creative") in s, f"round {k}: the right mode")
            g.check(("lampbean" in inv) == one, f"round {k}: what was carried")
            g.check(("difficulty harsh" in inv) == one, f"round {k}: the world's own rules")
            g.do("tap escape; wait 0.1")
            g.sees("One" if one else "Two")
            g.press("Save and leave")
            g.sees("Continue", 10)
            rss.append(g.memory())
        print("   memory in MB after each round:", rss, flush=True)
        half = rss[len(rss) // 2:]
        g.check(half[-1] - half[0] < 12 * len(half), "memory settles")
        g.check(len(os.listdir(f"/proc/{g.p.pid}/fd")) < 80, "no files left open")


def wear():
    """Quality and shaders by hand, at the menu and in a world, kept for the next run."""
    with Menu("wear") as g:
        g.press("Settings", "Picture", "Medium")
        g.check("preset medium" in g.file("gfx.txt"), "quality is kept")
        g.press("Shaders", "Neon")
        g.do("wait 0.6")
        g.check(g.file("shader.txt").strip() == "neon", "the shader is kept")
        g.shot("neon")
        g.press("Back")
        g.new_world("Bright", seed="3")
        g.press("Make it and play")
        g.do("wait 1.5; tap escape; wait 0.3")
        g.press("Settings", "Shaders")
        knob = re.search(r"\n  (\w+) ([\d.]+)  \(", g.cmd("shader"))
        g.check(bool(knob), "it has knobs")
        before = g.cmd("shader")
        g.shot("shaders")
        x, y = g.words("None")[0]
        g.do(f"point {x / 1280:.4f} {y / 720:.4f}; wheel -30; wait 0.2")
        g.shot("knobs")
        g.slide("Brightness of the lines", 260)
        g.check(g.cmd("shader") != before, "a slider turns a knob")
        g.do("wheel 30; wait 0.2")
        g.press("None")
        g.do("wait 0.5")
        g.check(g.file("shader.txt").strip() == "" and "no shader is on" in g.cmd("shader"), "and off again")


def display():
    """The Display page: each choice takes and is kept, and a mode nobody says yes to goes back by itself.
    Nobody sees this window, so the screen is never really switched: that part needs a person and a monitor."""
    with Menu("display") as g:
        kept = lambda: g.file("display")
        g.press("Settings", "Display")
        g.shot("window")
        g.clear()
        g.press("Fills the screen")
        g.check("mode borderless" in kept(), "a window over the whole screen is kept at once")
        g.press("In a window", "Window size", "1024 \u00d7 600")
        g.check("size 1024x600" in kept() and "mode window" in kept(), "a window size is kept")
        g.press("Draw less finely when it would stutter")
        g.check("hold screen" in kept(), "the automatic scale holds the screen's own rate at first")
        g.press("90")
        g.check("hold 90" in kept(), "or what one asks for")
        g.clear()
        g.shot("auto")
        g.press("Draw less finely when it would stutter")
        g.check("hold off" in kept(), "and off again, by choice")
        g.press("Adaptive")
        g.check("sync adaptive" in kept(), "V-sync is kept")
        g.cmd("display scale 150")
        g.sees("150%")
        g.sees("finer than the window")
        g.cmd("display limit 120")
        g.sees("120 a second")
        g.cmd("display scale 100")
        g.press("Full screen")
        g.sees("Keep this?", 3)
        g.shot("keep")
        g.check("mode window" in kept(), "a mode waiting for a yes is not kept yet")
        g.press("Go back")
        g.hides("Keep this?", 2)
        g.press("Full screen")
        g.sees("Keep this?", 3)
        g.hides("Keep this?", 14)
        g.check("mode window" in kept(), "without an answer it goes back by itself")
        g.press("Full screen", "Keep it")
        g.check("mode full" in kept(), "with a yes it stays")
        g.shot("full")
        g.press("In a window", "Picture", "Every choice")
        g.sees("How far shadows reach")
        g.shot("fine")
        g.clear()
        g.press("Near")
        g.check("shadows 1" in g.file("gfx.txt"), "a knob of its own is kept")
        g.sees("Detail is your own mix.")


def looks():
    """Dark, light and automatic: chosen by hand, by command, and by the sun."""
    with Menu("looks") as g:
        g.press("Settings", "Picture")
        below = g.words("Field of view")
        g.shot("dark")
        g.clear()
        g.check(g.do("on Light; click left; wait 0.2"), "light is a press away")
        g.check("appearance light" in g.file("settings"), "and kept")
        g.shot("light")
        g.press("Automatic")
        g.sees("Light by day and dark by night.")
        g.shot("auto")
        g.check(below and below == g.words("Field of view"), "what stands below keeps its place")
        g.cmd("appearance dark clear")
        g.do("wait 0.3")
        g.check("appearance dark\n" in g.file("settings"), "a command does the same and is kept")


def pictures(theme="dark"):
    """Pictures of every kind are really there, not only their words: each kind has its own numbers in the shader
    (game/picture_numbers.blood), and once two kinds shared some and all icons went grey."""
    with Menu(f"pictures-{theme}") as g:
        art = lambda name: open(f"{ROOT}/shaders/pictures/{name}.png", "rb").read()
        pack = f"{g.home}/packs/Bright"
        os.makedirs(f"{pack}/assets/minecraft/textures/item")
        for path, data in [("pack.mcmeta", b'{"pack": {"pack_format": 34, "description": "Two pictures"}}'), ("pack.png", art("neon")), ("assets/minecraft/textures/item/iron_ingot.png", art("planet"))]:
            with open(f"{pack}/{path}", "wb") as f:
                f.write(data)
        with open(f"{g.home}/plugins/springs.blood", "w") as f:
            f.write(open(f"{ROOT}/plugins/springs.blood").read())
        g.cmd(f"appearance {theme}")

        def beside(text, x0, y0, x1, y1, what):
            """Looks at a part of the window told from where a piece of text stands."""
            boxes = g.words(text)
            g.check(bool(boxes), f"finds `{text}`")
            x, y = boxes[0]
            return look(x + x0, y + y0, x + x1, y + y1, what)

        def look(x0, y0, x1, y1, what):
            g.check(g.lively("now", x0, y0, x1, y1), what)
            return patch(f"{g.home}/shots/now.png", x0, y0, x1, y1)

        def apart(all, what):
            """A picture of the wrong thing is as good as none, and the same one everywhere is how that looks."""
            far = lambda a, b: sum(abs(p - q) for p, q in zip(a, b)) / len(a)
            g.check(all and min(far(a, b) for i, a in enumerate(all) for b in all[:i]) > 8, what)

        # Icons first: the view that Settings shows would hide that something else is missing.
        g.press("Texture packs")
        beside("Bright", -58, 14, -18, 34, "a pack's own icon")
        g.press("Bright")
        g.do("wait 0.6")
        g.press("Done")
        g.new_world("Red Hollow", creative=True, seed="77")
        g.press("Make it and play")
        g.do("wait 1")
        g.plugged("springs v1: running", "the plugin runs", 40)
        g.cmd("give iron_ingot 1", "give raw_copper 1", "give bonestone 1")
        g.do("wait 0.6")
        apart([look(430 + 56 * k, 658, 450 + 56 * k, 676, f"{what} on the belt") for k, what in enumerate(["an item's picture from a pack", "an item's own picture", "a block"])], "and each is its own")
        g.do("tap escape; wait 0.3")
        g.press("Plugins")
        beside("1 block and 1 recipe", 4, 23, 20, 40, "what a plugin adds")
        g.press("Settings", "Shaders")
        apart([beside(name, 10, -90, 120, -20, f"the picture of {name}") for name in ["Abyss", "Ink", "Neon", "None"]], "and each is its own")
        g.press("Picture")
        apart([beside(name, 20, 30, 200, 130, name) for name in ["As it looks now", "Up close"]], "and up close is another view")
        g.do("tap escape; wait 0.2")
        g.press("Save and leave")
        g.sees("Continue", 15)
        g.press("Worlds")
        look(110, 150, 660, 330, "the photograph of a world")


def sound():
    """The Sound page. Nothing is played: a hidden game opens no speakers."""
    with Menu("sound") as g:
        kept = lambda: g.file("volume")
        g.press("Settings", "Sound")
        g.sees("Playing now")
        g.shot("sound")
        g.clear()
        g.press("Rarely")
        g.check("music_often rarely" in kept(), "how often is kept")
        g.press("Both")
        g.check("music_from both" in kept(), "where from is kept")
        g.cmd("volume interface 35")
        g.sees("35%")
        g.check("interface 35" in kept(), "a volume of its own for the interface")
        g.slide("Everything", 200)
        g.check("master 80" not in kept(), "a slider turns a volume")
        g.press("Always")
        g.do("wait 1")
        g.do("wheel -8; wait 0.2")
        g.press("Silent while another window is in front")
        g.check("hush false" in g.file("settings"), "sound can go on behind")
        g.shot("playing")
        g.press("Back")


def comfort():
    with Menu("comfort") as g:
        g.press("Settings", "Comfort")
        g.shot("comfort")
        g.clear()
        g.press("Reduced motion", "Reduced transparency", "Numbers beside health, stamina and the rest", "Name what I look at")
        kept = g.file("settings")
        g.check(all(l in kept for l in ["still true", "appearance dark solid", "numbers true", "names false"]), "the switches are kept")
        g.do("wait 0.2")
        g.slide("Shaking", -4)
        g.sees("Off")
        g.check("shake 0" in g.file("feel.txt"), "shaking is off and kept")


def tunes():
    """Make your own, behind the Sound page: a piece made from words by a stand-in for the model, on the main menu and in a world."""
    with Menu("tunes", env={"BLOODCRAFT_MAKER_MB": "100"}) as g:
        g.press("Settings", "Sound", "Make your own")
        g.sees("Back to sound")
        g.sees("Nothing here makes music yet")
        g.clear()
        g.shot("unable")
        g.check(g.cmd("sound device 99").startswith("error: no such device"), "choosing speakers is not taken for a sound to make")
        with open(f"{g.home}/maker.py", "w") as f:
            f.write("import json, shutil, sys, time\nq = json.load(open(sys.argv[1]))\ntime.sleep(1)\n"
                    "if 'broken' in q['prompt']: print('the strings broke'); sys.exit(1)\n"
                    f"open({g.home!r} + '/asked', 'w').write(json.dumps(q))\nshutil.copy({ROOT!r} + '/tests/audio/tone.ogg', q['out'])\n")
        with open(f"{g.home}/maker", "w") as f:
            f.write(f"{sys.executable} {g.home}/maker.py\n")
        g.sees("Make it", 10)
        g.clear()
        g.shot("able")
        g.cmd("appearance light")
        g.do("wait 0.3")
        g.shot("able-light")
        g.cmd("appearance dark")
        g.write("slow harp", "a broken harp")
        g.press("Make it")
        g.sees("the strings broke", 15)
        g.write("a broken harp", "slow bells $(touch HACKED) &")
        g.press("Night", "3 minutes", "Make it")
        g.sees("Give up")
        g.sees("Ready", 15)
        g.clear()
        g.shot("ready")
        g.check('"mood": "night"' in g.file("asked") and '"seconds": 180' in g.file("asked") and "$(touch HACKED)" in g.file("asked"), "the page's choices reach the program")
        g.write("a title", "Low bells")
        g.press("Keep")
        g.sees("Make it")
        g.check("Low bells | night" in g.file("music/music.list"), "the piece is kept for its moment")
        g.press("Back")
        g.new_world("Bells", seed="5")
        g.press("Make it and play")
        g.do("wait 1.5; tap escape; wait 0.3")
        g.press("Settings", "Sound")
        g.sees("Which music")
        g.clear()
        g.shot("paused")
        g.press("Make your own", "Back to sound")
        g.sees("Which music")
        g.press("Make your own", "Picture", "Sound")
        g.sees("Which music")


def held(size, glass, tag, part=None):
    """Every screen on one phone's glass, by controller or by fingers: nothing may lie over anything, and all of it is in reach."""
    Menu.glass = glass
    Menu.w, Menu.h = map(int, size.split(","))
    (part or look_menus)(size, tag)


def look(size, tag):
    """Every screen at one size, for people to look at."""
    look_menus(size, tag)
    look_inside(size, tag)


def look_menus(size, tag):
    """What there is before a world is made or opened."""
    with Menu(f"look-{tag}", size=size) as g:
        g.do("wait 1")
        g.shot("home")
        for page in ["Servers", *([] if PHONE else ["Companion"]), "Plugins", "Texture packs", "Settings", "Character"]:
            g.press(page)
            g.shot(page.split()[0].lower())
            g.clear()
            if page == "Settings":
                for t in ["Comfort", "Display", "Picture", "Shaders", "Sound", "Keys", *(["Touch", "Controller"] if PHONE else [])]:
                    g.press(t)
                    g.shot(t.lower())
                    g.clear()
            if page == "Servers":
                g.press("Add a server")
                g.shot("add")
                g.clear()
                g.write("192.168.1.20", "play.example.org")
                g.write("Optional.", "The Long Table")
                g.press_last("Save")
                g.sees("The Long Table")
                g.shot("servers")
                g.clear()
            g.press("Done" if page == "Texture packs" else "Back")


def look_inside(size, tag):
    """The same, from making a world on."""
    with Menu(f"inside-{tag}", size=size) as g:
        g.new_world("Red Hollow", seed="9", shared=True)
        g.shot("new")
        g.clear()
        g.press("Just me", "Make it and play")
        g.do("wait 4")
        g.shot("play")
        g.do("tap escape; wait 0.3")
        g.shot("pause")
        for page in ["Players", "World rules", "How to play", "Friends"]:
            g.press(page)
            g.shot("pause-" + page.split()[0].lower())
            g.clear()
        g.press("Texture packs", "Done")
        g.do("tap escape; wait 0.3")
        g.press("Save and leave")
        g.sees("Continue", 10)
        g.shot("home2")
        g.press("Worlds")
        g.shot("worlds")
        g.clear()


def bag(g, text=None):
    return re.search(r'"held":.*"looking', text or g.cmd("query player"))[0]


def press_last(g, text):
    """Presses the lowest, rightmost piece of text that is exactly `text`: the button of a question on top."""
    boxes = g.words(text)
    g.check(bool(boxes), f"finds `{text}`")
    if boxes:
        x, y = max(boxes, key=lambda b: (b[1], b[0]))
        g.at(x, y)


def figure():
    """The Character page: the figure walks, turns and holds things, by pointer and by keys, and stands still for whoever wants less movement."""
    with Menu("figure") as g:
        g.press("Settings", "Comfort", "Reduced motion", "Back")
        # How many in a hundred numbers of the picture are clearly others.
        far = lambda a, b: 100 * sum(abs(p - q) > 24 for p, q in zip(a, b)) / len(a)

        def seen(name):
            g.do("wait 0.35")
            g.shot(name)
            return patch(f"{g.home}/shots/{name}.png", 100, 150, 375, 500)

        g.press("Character", "Ready-made", "Mossback")
        g.do("until 5 see slow, kind")
        first = seen("figure")
        g.clear()
        g.check(far(first, seen("again")) < 0.1, "it stands still when movement is off")
        x, y = g.words("#hold 2")[0]
        g.at(x, y)
        held = seen("holds")
        g.check(far(first, held) > 0.3, "a blade is in its hand")
        g.do("button right; wait 0.1; button a; wait 0.2" if PAD else "tap tab; wait 0.1; tap tab; wait 0.1; tap enter; wait 0.2")
        g.check(far(held, seen("keys")) > 0.3, "keys change what it holds")
        g.press("Walking")
        g.check(far(seen("walks"), seen("walks2")) > 0.3, "it walks when asked to")
        g.press("Walking")
        still = seen("stands")
        g.do("on @230,350; button a" if PAD else "point 0.18 0.4; press left; wait 0.05; point 0.23 0.4; wait 0.1; release left")
        g.check(far(still, seen("turned")) > 0.3, "A turns it" if PAD else "dragging turns it")


def words(g, text):
    before = len(g.file("log"))
    g.do("wait 0.05; words")
    got = [re.match(r"  (-?\d+),(-?\d+) (.*)", l) for l in g.file("log")[before:].splitlines()]
    return [(int(m[1]), int(m[2])) for m in got if m and m[3] == text]


def at(g, x, y):
    w, h = g.w, g.h
    if PAD:
        g.do(f"on @{x + 6},{y + 4}; button a; wait 0.2")
        return
    g.do(f"point {(x + 6) / w:.5f} {(y + 4) / h:.5f}; click left; wait 0.2")


def slide(g, name, x):
    """Presses a slider so far along it, or takes it all the way down by controller."""
    if PAD:
        g.do(f"on {name}; button left 3; wait 0.2")
        return
    at = g.words(name)[0]
    g.at(at[0] + x, at[1] + 21)


def row_press(g, name, button):
    rows, all = g.words(name), g.words(button)
    g.check(bool(rows and all), f"finds `{button}` beside `{name}`")
    if rows and all:
        g.at(*min(all, key=lambda p: abs(p[1] - rows[0][1])))


def play_row(g, name):
    """A press chooses a world in the list, and Play opens it."""
    g.press(name, "Play")


def do_ask(g, line):
    """Types a line in the console, as a player elsewhere would, and answers what came back."""
    # A controller has no key for the console: what one says there with / in front is a command as well.
    say = f"button left; until 3 see #key q; type /{line}" if PAD else f"tap /; wait 0.1; type {line}"
    g.do(f"tap escape; tap escape; wait 0.3; {say}; wait 0.1; tap enter; wait 0.6")
    before = len(g.file("log"))
    g.do("words")
    said = g.file("log")[before:]
    g.do("tap escape; wait 0.1; tap escape; wait 0.2")
    g.press("Players")
    return said


def memory(g):
    return int(re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{g.p.pid}/status").read())[1]) // 1024


for f in (press_last, words, at, slide, row_press, play_row, do_ask, memory):
    setattr(Menu, f.__name__, f)
Menu.w, Menu.h = 1280, 720

PARTS = {"solo": solo, "friends": friends, "doors": doors, "rounds": rounds, "named": named, "asked": asked, "searches": searches, "plugins": plugins, "gifts": gifts, "seeds": seeds, "sown": sown, "keys": keys, "keen": keen, "strangers": strangers, "wear": wear, "display": display, "looks": looks, "figure": figure, "pictures": pictures, "pictures-light": lambda: pictures("light"), "sound": sound, "tunes": tunes, "comfort": comfort, "cover": lambda: held("1972,1248", "2.625", "cover"), "cover-inside": lambda: held("1972,1248", "2.625", "cover", look_inside), "inner": lambda: held("2448,1848", "2.625", "inner"), "inner-inside": lambda: held("2448,1848", "2.625", "inner", look_inside), "long": lambda: held("2340,1080", "2.75,80,0,0,0", "long"), "long-inside": lambda: held("2340,1080", "2.75,80,0,0,0", "long", look_inside), "look": lambda: look("1280,720", "720"), "look4k": lambda: (setattr(Menu, "w", 3840), setattr(Menu, "h", 2160), look("3840,2160", "4k"))}

if __name__ == "__main__":
    todo = sys.argv[1:] or ["solo", "friends", "doors", "rounds", "named", "asked", "searches", "strangers", "plugins", "gifts", "seeds", "sown", "keys", "keen", "wear", "display", "looks", "figure", "pictures", "sound", "tunes", "comfort"]
    if len(todo) > 1:
        runs = [(t, subprocess.Popen([sys.executable, __file__, t], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for t in todo]
        code = 0
        for t, p in runs:
            out = p.communicate()[0]
            with open(f"{ROOT}/.build/play/menu-{t}.txt", "w") as f:
                f.write(out)
            code |= p.returncode
            fails = [l for l in out.splitlines() if "!" in l or "Error" in l or "Lost" in l or "memory in" in l]
            print(f"{t}: {'ok' if p.returncode == 0 else 'FAILED'}, {out.count('   ok ')} checks", *fails, sep="\n", flush=True)
        sys.exit(code)
    t = time.time()
    try:
        PARTS[todo[0]]()
    except Lost as e:
        bad.append(str(e))
        print("   ! lost:", e)
    print(f"{todo[0]}: {len(bad)} failed, {time.time() - t:.0f} s")
    sys.exit(1 if bad else 0)
