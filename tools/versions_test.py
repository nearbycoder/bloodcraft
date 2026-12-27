#!/usr/bin/env python3
"""versions_test.py [DIR]  tries tools/versions.py with a made-up list: twelve versions, a trial, a draft that nobody may
see, and notes that mean harm. With DIR it also writes that page there, to be looked at. It asks no network."""
import copy, subprocess, sys
from html.parser import HTMLParser
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import versions as V

FILES = ["Bloodcraft-android-arm64.apk", "Bloodcraft-linux-arm64.AppImage", "Bloodcraft-linux-arm64.tar.gz", "Bloodcraft-linux-x86_64.AppImage", "Bloodcraft-linux-x86_64.tar.gz", "Bloodcraft-macos-arm64.dmg",
         "Bloodcraft-server-linux-arm64.tar.gz", "Bloodcraft-server-linux-x86_64.tar.gz", "Bloodcraft-windows-x86_64-setup.exe", "Bloodcraft-windows-x86_64.zip"]
NOTES = """Version {n} is made up. It has *everything* a young game needs, and a [guide](https://github.com/nearbycoder/bloodcraft/blob/main/docs/SERVER.md).

## Get it

Not shown.

## New

- **Boats.** They float, and `/boat` calls yours.
- **Snow that stays.** It lies until
  spring comes.
- **Louder thunder.**
- **Doors** of every wood.
- **A map** with your own marks; see above.
- **A sixth thing**, which is only in the full notes.

## Good to know

- Boats don't carry animals yet.

To check a download: never shown.

## What's Changed

* by @somebody in https://example.org/1
"""
HARM = """<script>alert(1)</script> Hello <img src=x onerror=alert(2)> [one](javascript:alert(3)) [two](https://good.example/"onmouseover=alert(4)) [three](https://a@evil.example/) [four](http://plain.example/) ![five](https://pixel.example/x.png) [six](https://ok.example/`"><b>`) [seven](//evil.example)

## New

- </li></ul></main><h1>Mine</h1> **bold <i>x</i>**
- `<style>*{display:none}</style>` &lt;b&gt; \0001\0 \u202egnp.exe
- <!-- /versions --> <!-- downloads:list -->
"""


def release(tag, day, body=None, files=FILES, **more):
    return {"tag_name": tag, "name": tag, "draft": False, "prerelease": False, "published_at": f"2027-{day}T10:00:00Z", "body": NOTES.format(n=tag[1:]) if body is None else body, **more,
            "assets": [{"name": f, "state": "uploaded", "size": 31_000_000 + 1_234_567 * i, "digest": "sha256:" + f"{hash_(tag + f):064x}"} for i, f in enumerate([*files, V.SUMS] if files else [])]}


def hash_(s):
    import hashlib
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def made_up():
    days = ["01-04", "02-01", "02-20", "03-15", "04-02", "05-09", "06-01", "06-30", "08-12", "09-03"]
    tags = ["v0.1.0", "v0.2.0", "v0.2.1", "v0.3.0", "v0.4.0", "v0.5.0", "v0.6.0", "v0.9.0", "v0.10.0", "v0.10.1"]
    full = [release(t, d, files=["Bloodcraft-linux-x86_64.tar.gz"] if t == "v0.1.0" else FILES) for t, d in zip(tags, days)]
    full[5]["body"] = HARM
    return full + [release("v0.8.0", "10-01"), release("v0.11.0", "10-20"), release("v0.12.0-rc.1", "11-02", prerelease=True), release("v0.12.0-rc.2", "11-03", draft=True, prerelease=True, body="SECRET"),
                   release("v0.13.0", "11-04", draft=True, published_at=None, body="SECRET"), release("blood-0.0.19-windows", "11-05", prerelease=True, body="SECRET")]


class Seen(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags, self.links, self.ids = [], [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.links += [a["href"]] if tag == "a" else []
        self.ids += [a["id"]] if "id" in a else []
        assert not [k for k in a if k.startswith("on")], f"{tag} listens: {a}"


def main():
    faults = {"v0.4.0": ["The moon can be <square>."]}
    shell = (V.HERE / "index.html").read_text()
    text = V.page(V.clean(made_up()), faults, shell)
    if len(sys.argv) > 1:
        Path(sys.argv[1], "index.html").write_text(text)
    body = Seen(text[text.index("<main"):text.index("</main>\n\n<footer")])
    bad = []

    def is_(ok, what):
        print("ok  " if ok else "BAD ", what)
        if not ok:
            bad.append(what)

    tags = [i for i in body.ids if i.startswith("v")]
    is_(tags == ["v0.11.0", "v0.12.0-rc.1", "v0.10.1", "v0.10.0", "v0.9.0", "v0.8.0", "v0.6.0", "v0.5.0", "v0.4.0", "v0.3.0", "v0.2.1", "v0.2.0", "v0.1.0"], f"by number, the newest full one on top, the trial apart: {tags}")
    is_(not [w for w in ("SECRET", "rc.2", "0.13", "blood-0.0.19") if w in text], "no draft, and no release that isn't the game, not even a name")
    is_(not {"script", "img", "style", "i", "h1"} & set(body.tags), "nothing in a note becomes a tag of its own")
    is_("&lt;script&gt;alert(1)" in text and "The moon can be &lt;square&gt;." in text, "it is shown as the words it is")
    odd = [u for u in body.links if not u.startswith("https://github.com/nearbycoder/bloodcraft/")]
    is_(not odd, f"no link but to https, without a trick in it: {odd}")
    is_(text.count("<!-- versions:") == 3 and V.page(V.clean(made_up()), faults, text) == text, "written twice, it is the same")
    want = {f"{V.AT}/download/{t}/{f}" for t in tags for f in ([*FILES, V.SUMS] if t != "v0.1.0" else ["Bloodcraft-linux-x86_64.tar.gz", V.SUMS])}
    is_({u for u in body.links if "/download/" in u} == want, f"{len(want)} downloads, each by its version")
    is_("until spring comes" in text and "a sixth thing" not in text.lower() and "Not shown" not in text and "@somebody" not in text and "never shown" not in text, "a few lines of what was new")
    is_("with your own marks." in text and "see above" not in text, "no pointing at a part of the notes that isn't here")
    is_("not made for Mac, Windows or Linux on ARM" in text, "says for whom a version was not made")
    is_("Known faults" in text and "Boats don&#x27;t carry" in text, "faults kept by hand, or else what the notes say")
    # Where the list comes from
    old, real = V.clean(made_up()[:3]), V.kept
    V.kept = lambda: old
    try:
        def broken(url):
            raise OSError("no line")
        live = V.clean(made_up())
        is_(V.fetch(broken, 0) == old, "without GitHub and website, the copy here")
        is_(V.fetch(lambda u: live if u == V.LIVE else broken(u), 0) == live, "without GitHub, what the website has")
        is_(V.fetch(lambda u: old[1:] if u == V.LIVE else [], 0) == old, "but not when that is older, and an empty answer is none")
        many = [release(f"v1.{i}.0", "01-01", files=[]) for i in range(130)]
        is_(len(V.fetch(lambda u: many[:100] if u.endswith("page=1") else many[100:], 0)) == 130, "more than a hundred")
    finally:
        V.kept = real
    only = V.page(V.clean([release("v0.2.0-rc.1", "01-01", prerelease=True)]), {}, shell)
    is_('class="newest"' not in only and 'id="v0.2.0-rc.1"' in only, "a trial alone is never the newest")
    # Android installs only what counts higher, so its numbers have to rise the way the versions do.
    made = ["0.2.0", "0.2.1-alpha.2", "0.2.1-beta.1", "0.2.1-beta.12", "0.2.1-rc.1", "0.2.1-rc.10", "0.2.1", "0.2.2-rc.1", "0.2.10", "0.3.0-beta.1", "0.3.0", "0.10.0", "1.0.0"]
    number = [int(subprocess.run([Path(__file__).with_name("phone") / "number", v], capture_output=True, text=True, check=True).stdout) for v in made]
    is_(sorted(made, key=lambda v: V.order({"tag": "v" + v})) == made and sorted(set(number)) == number and number[-1] < 2_100_000_000, "Android's numbers rise with the versions")
    print(f"{len(bad)} wrong" if bad else "all right")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
