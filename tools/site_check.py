#!/usr/bin/env python3
"""site_check.py          looks over site/ before it is published: links, pictures, downloads, sizes. Exit 1 if something is wrong.
site_check.py --write  first writes the downloads into the pages, between their marks: those of site/downloads.json that the
                       newest version in site/versions/list.json has. tools/versions.py keeps that list and its page

Standard library only. It reads the pages the way a browser would and touches no network."""
import html, json, os, re, struct, sys, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import versions

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HOME = "https://bloodcraft.app"
REPO = "https://github.com/nearbycoder/bloodcraft"
MARK = re.compile(r"(<!-- downloads:(\w+) -->\n)(.*?)([ \t]*<!-- /downloads -->)", re.S)
wrong = []


def bad(where, what):
    wrong.append(f"{where}: {what}")


# Downloads: the newest version says what exists, and the pages carry it, so that they work without a script.
# Files for one kind of computer stand together, best first: the first that is ready is the button, the rest are links.
KINDS = {"AppImage": "AppImage", "gz": "as a .tar.gz", "dmg": "disk image", "exe": "installer", "zip": "as a .zip", "apk": "app"}
STEPS = {
    "AppImage": "<li>Download it.</li>\n<li>Allow it to run: in your file manager, under Properties, or with <code>chmod +x {a}</code>.</li>\n<li>Double-click it.</li>",
    "gz": "<li>Unpack it anywhere: <code>tar xf {a}</code></li>\n<li>Start it: <code>{dir}/Bloodcraft</code></li>",
    "dmg": "<li>Open it and drag Bloodcraft to Applications.</li>\n<li>Start it from there. The Mac asks once whether you want to.</li>",
    "exe": "<li>Run it. It needs no administrator.</li>\n<li>The game isn’t signed on Windows, so you may see “Windows protected your PC”. If you downloaded it here, press <em>More info</em>, then <em>Run anyway</em>.</li>\n<li>Start Bloodcraft from the Start menu.</li>",
    "apk": "<li>Open it on the phone, and allow your browser to install apps when Android asks.</li>\n<li>Play Protect may say it doesn’t know the maker. If you downloaded it here, install it anyway.</li>\n<li>It is a first trial, played on one real device so far. Join friends by address or on the same network; invite codes don’t work there yet.</li>",
    "zip": "<li>Unpack it anywhere.</li>\n<li>Start <code>Bloodcraft.exe</code>.</li>",
}


def machines(d):
    """[(first entry, the files that are ready)], one for each kind of computer, in the order of the list."""
    out = {}
    for f in d["files"]:
        out.setdefault((f["os"], f["cpu"]), (f, []))[1].extend([f] if f["ready"] else [])
    return list(out.values())


def kind(f):
    return f["asset"].rsplit(".", 1)[1]


def server(d):
    """One quiet row for those who keep a world open, once there is a file for them. It names no kind of computer, so site.js never takes it for the visitor's."""
    go = " ".join(f'<a href="{d["from"]}{f["asset"]}">{html.escape(f["for"])}</a>' for f in d["servers"] if f["ready"])
    return [f'<li class="server"><h3><a href="{REPO}/blob/main/docs/SERVER.md">A server that is always on</a></h3><p class="quiet">For Linux, no screen needed</p><p>{go}</p></li>'] if go else []


def rows(d):
    out = []
    for f, ready in machines(d):
        go = '<span class="wait">Not yet</span>'
        if ready:
            go = f'<a class="act" href="{d["from"]}{ready[0]["asset"]}">Download</a>' + "".join(f' <a class="or" href="{d["from"]}{g["asset"]}">or {KINDS[kind(g)]}</a>' for g in ready[1:])
        out.append(f'<li data-os="{f["os"]}" data-cpu="{f["cpu"]}"><h3>{html.escape(f["name"])}</h3><p class="quiet">{html.escape(f["for"])}</p>{go}</li>')
    return "\n".join(out + server(d)) + "\n"


def steps(d):
    """How to start each kind of file somebody can have, one list for each."""
    out, seen = [], set()
    for f, ready in machines(d):
        for g in ready[:1]:
            if (g["os"], kind(g)) in seen:
                continue
            seen.add((g["os"], kind(g)))
            name = {"linux": "Linux", "macos": "macOS", "windows": "Windows", "android": "Android"}[g["os"]]
            out.append(f"<h3>First steps on {name}</h3>\n<ol>\n" + STEPS[kind(g)].format(a=g["asset"], dir=g["asset"].removesuffix(".tar.gz")) + "\n</ol>")
    return "\n".join(out) + "\n"


def button(d):
    """The way in for whoever has no script; site.js makes it the visitor's own download."""
    if len({f["os"] for f, ready in machines(d) if ready}) > 1:
        return '<a class="act" href="#download">Download</a>\n'
    for f, ready in machines(d):
        if ready:
            return f'<a class="act" href="{d["from"]}{ready[0]["asset"]}">Download for {html.escape(f["name"])}</a>\n'
    return f'<a class="act" href="{REPO}">See the source</a>\n'


def downloads(write):
    d, listed = json.loads((SITE / "downloads.json").read_text()), versions.kept()
    has = {f["name"] for f in (versions.newest(listed) or {"files": []})["files"]}
    for f in d["files"] + d["servers"]:
        f["ready"] = f["asset"] in has
    want = {"list": rows(d), "button": button(d), "steps": steps(d)}
    for p in SITE.rglob("*.html"):
        s = p.read_text()
        t = MARK.sub(lambda m: m[1] + want[m[2]] + m[4], s)
        if s != t:
            if write:
                p.write_text(t)
                print(f"wrote the downloads into {p.relative_to(ROOT)}")
            else:
                bad(p.relative_to(SITE), "its downloads differ from the newest version's; run tools/site_check.py --write")
    p = versions.HERE / "index.html"
    if p.read_text() != versions.page(listed, json.loads((versions.HERE / "faults.json").read_text()), p.read_text()):
        bad(p.relative_to(SITE), "differs from list.json and faults.json; run tools/versions.py")
    return {d["from"] + f["asset"] for f in d["files"] + d["servers"] if f["ready"]} | {d["from"] + d["sums"]} | versions.addresses(listed)


def spread(film):
    """/clip/open-{day,night}{,-tall} is four films, each there twice, as .webm and .mp4. See films in site.js."""
    m = re.search(r"\{([^}]*)\}", film)
    return [u for w in m[1].split(",") for u in spread(film[:m.start()] + w + film[m.end():])] if m else [film] * bool(film)


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.path, self.ids, self.links, self.heads, self.metas = path, [], [], [], {}
        self.title, self.lang, self.in_title, self.canon = "", "", False, ""
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        a, where = dict(attrs), f"{self.path.relative_to(SITE)}:{self.getpos()[0]}"
        if "id" in a:
            if a["id"] in self.ids:
                bad(where, f'two things are called #{a["id"]}')
            self.ids.append(a["id"])
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "title" and not self.title:
            self.in_title = True
        if tag == "meta":
            self.metas[a.get("name") or a.get("property") or ""] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canon = a["href"]
        if re.fullmatch("h[1-6]", tag):
            self.heads.append((int(tag[1]), where))
        if tag == "img":
            if "alt" not in a:
                bad(where, "a picture without alt")
            if not (a.get("width") and a.get("height")):
                bad(where, "a picture without its size, so the page would move")
        if tag == "video" and "autoplay" in a and "muted" not in a:
            bad(where, "a clip that starts by itself with sound")
        for k in ("href", "src", "poster", "data-large"):
            if a.get(k):
                self.links.append((a[k], where, tag))
        for u in spread(a.get("data-film") or ""):
            self.links += [(f"{u}.webm", where, tag), (f"{u}.mp4", where, tag)]
        for part in (a.get("srcset") or "").split(","):
            if part.strip():
                self.links.append((part.split()[0], where, tag))

    def handle_data(self, s):
        if self.in_title:
            self.title += s

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


def target(url):
    """The file a path of this site is served from."""
    p = SITE / unquote(url).lstrip("/")
    return p / "index.html" if url.endswith("/") else p


def main():
    allowed = downloads("--write" in sys.argv)
    pages = {p: Page(p) for p in SITE.rglob("*.html")}
    used = set()

    def follow(url, base, where, tag=""):
        u = urlsplit(urljoin(HOME + base, url))
        full = u.geturl()
        if u.scheme in ("data", "mailto"):
            return
        if u.scheme == "http":
            bad(where, f"not encrypted: {full}")
        if u.netloc != "bloodcraft.app":
            if tag not in ("a", ""):
                bad(where, f"loads something from elsewhere: {full}")
            if re.search("/releases/(latest/)?download/", full) and full not in allowed:
                bad(where, f"a download that isn't there yet: {full}")
            return
        if u.path == "/play/" and tag == "a":
            return    # the game itself: pages.yml puts it there and only then shows the links
        f = target(u.path)
        if not f.is_file():
            return bad(where, f"leads nowhere: {url}")
        used.add(f)
        if u.fragment and f in pages and u.fragment not in pages[f].ids:
            bad(where, f"no #{u.fragment} on that page: {url}")

    for p, page in pages.items():
        rel = p.relative_to(SITE)
        base = "/" + str(rel).removesuffix("index.html")
        used.add(p)
        for url, where, tag in page.links:
            if tag == "link" and url.startswith(HOME):
                continue
            follow(url, base, where, tag)
        if not page.title.strip() or not page.lang:
            bad(rel, "no title or no language")
        if not page.metas.get("description"):
            bad(rel, "no description")
        if sum(n == 1 for n, _ in page.heads) != 1:
            bad(rel, "should have one h1")
        for (a, _), (b, where) in zip(page.heads, page.heads[1:]):
            if b > a + 1:
                bad(where, f"a heading jumps from h{a} to h{b}")
        if rel.name != "404.html":
            if page.canon != HOME + base:
                bad(rel, f"its canonical address should be {HOME + base}")
            og = page.metas.get("og:image", "")
            if not og.startswith(HOME + "/"):
                bad(rel, "og:image needs a full address")
            elif not target(urlsplit(og).path).is_file():
                bad(rel, "og:image leads nowhere")
            else:
                f = target(urlsplit(og).path)
                used.add(f)
                b = f.read_bytes()
                if b[:4] == b"\x89PNG" and struct.unpack(">II", b[16:24]) != (1200, 630):
                    bad(rel, "og:image should be 1200 by 630")

    for css in SITE.rglob("*.css"):
        for url in re.findall(r"url\(([^)]+)\)", css.read_text()):
            follow(url.strip("'\""), "/" + str(css.relative_to(SITE).parent).lstrip("."), css.name, "css")
    for js in SITE.rglob("*.js"):
        for url in re.findall(r"""["'`](/[\w./-]+\.\w+)["'`]""", js.read_text()):
            follow(url, "/", js.name, "js")
    for f in SITE.rglob("*.webmanifest"):
        for i in json.loads(f.read_text())["icons"]:
            follow(i["src"], "/", f.name, "icon")

    listed = {e.text for e in ET.parse(SITE / "sitemap.xml").iter() if e.tag.endswith("loc")}
    real = {HOME + "/" + str(p.relative_to(SITE)).removesuffix("index.html") for p in pages if p.name != "404.html"}
    if listed != real:
        bad("sitemap.xml", f"differs from the pages: {sorted(listed ^ real)}")
    if (SITE / "CNAME").read_text().strip() != "bloodcraft.app":
        bad("CNAME", "should say bloodcraft.app")
    if f"Sitemap: {HOME}/sitemap.xml" not in (SITE / "robots.txt").read_text():
        bad("robots.txt", "doesn't name the sitemap")

    # The living piece of a world (site/live) fetches its own pictures: as many sheets as its list fills, and one for browsers that can't show it.
    if (SITE / "live/pictures.json").exists():
        p = json.loads((SITE / "live/pictures.json").read_text())
        mine = {SITE / "live/still.webp", *(SITE / f"live/sheet-{i}.webp" for i in range(-(-len(p["tone"]) // p["tiles"])))}
        used |= mine
        for f in mine:
            if not f.exists():
                bad(f.relative_to(SITE), "is missing")

    total = 0
    for f in SITE.rglob("*"):
        if f.is_symlink():
            bad(f.relative_to(SITE), "a link, which GitHub Pages refuses")
        if not f.is_file():
            continue
        total += f.stat().st_size
        if f.suffix in (".html", ".css", ".js", ".json", ".txt", ".svg", ".xml") and re.search(r"/home/\w|/Users/\w|[\w.]+@[\w-]+\.\w{2,}", re.sub(r"\S+\.woff2|@\w+-?\w*", "", f.read_text())):
            bad(f.relative_to(SITE), "has a home folder or an address in it")
        if f.suffix in (".avif", ".webp", ".jpg", ".png", ".svg", ".mp4", ".webm", ".m4a", ".ogg") and f not in used:
            bad(f.relative_to(SITE), "no page uses it")
    if total > 60e6:
        bad("site", f"{total / 1e6:.1f} MB is more than the 60 we allow")

    for w in wrong:
        print(w)
    print(f"{len(pages)} pages, {total / 1e6:.1f} MB: " + (f"{len(wrong)} wrong" if wrong else "all right"))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
