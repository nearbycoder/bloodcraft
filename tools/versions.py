#!/usr/bin/env python3
"""versions.py          writes https://bloodcraft.app/versions/ from site/versions/list.json, the releases as last seen
versions.py --fetch  asks GitHub for the releases first. Without an answer it takes the list the website has now, or else the one here, and says so

Standard library only. .github/workflows/pages.yml runs it each time the website is published. What a release says is
data: it is escaped, and only the Markdown our notes use comes through. Drafts never do, not even their names.
Faults found after a release go into site/versions/faults.json, by hand."""
import datetime, html, json, os, re, sys, time, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent.parent / "site/versions"
REPO = "nearbycoder/bloodcraft"
AT = f"https://github.com/{REPO}/releases"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
LIVE = "https://bloodcraft.app/versions/list.json"
TAG = re.compile(r"v(\d{1,4})\.(\d{1,4})\.(\d{1,4})(?:-([0-9A-Za-z.]{1,20}))?")
PAGE = "Bloodcraft-web.zip"    # the game in a browser, for pages.yml and nobody's download
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,99}")
MARK = re.compile(r"(<!-- versions:(\w+) -->\n)(.*?)([ \t]*<!-- /versions -->)", re.S)
SUMS = "SHA256SUMS.txt"
# How a file's name begins, whose it is, and which processor; then what each ending means. In the order they are shown.
SYSTEMS = [("Bloodcraft-macos-arm64", "Mac", "Apple silicon"), ("Bloodcraft-macos-x86_64", "Mac", "Intel"),
           ("Bloodcraft-windows-x86_64", "Windows", "Intel and AMD, 64-bit"), ("Bloodcraft-windows-arm64", "Windows on ARM", "ARM, 64-bit"),
           ("Bloodcraft-linux-x86_64", "Linux", "Intel and AMD, 64-bit"), ("Bloodcraft-linux-arm64", "Linux on ARM", "ARM, 64-bit"),
           ("Bloodcraft-android-arm64", "Android", "ARM, 64-bit"),
           ("Bloodcraft-server-linux-x86_64", "Server for Linux", "Intel and AMD, 64-bit"), ("Bloodcraft-server-linux-arm64", "Server for Linux on ARM", "ARM, 64-bit")]
KINDS = [(".dmg", "Disk image"), ("-setup.exe", "Installer"), (".AppImage", "AppImage"), (".apk", "App"), (".zip", ".zip"), (".tar.gz", ".tar.gz")]
USUAL = ["Mac", "Windows", "Linux", "Linux on ARM"]


# ---- The list
def parts(body):
    """What the page shows of a release's notes: the words before the first heading, what is new, and what is good to know."""
    out, at = {"intro": [], "new": [], "know": []}, "intro"
    for block in re.split(r"\n\s*\n", re.sub(r"\r\n?", "\n", body or "")[:60000]):
        fresh = True
        for line in block.strip().split("\n"):
            if head := re.match(r"#{1,6}\s+(.*)", line):
                word = head[1].strip().lower().replace("’", "'")
                at = "new" if word in ("new", "what's new", "what's in it") else "know" if word == "good to know" else ""
                fresh = True
                continue
            if not at or not line.strip():
                continue
            item = re.match(r"\s*[-*]\s+(.*)", line)
            if item or fresh or not out[at]:
                out[at].append(("- " if item else "") + (item[1] if item else line.strip()))
            else:
                out[at][-1] += " " + line.strip()
            fresh = False
    out = {k: [x for x in v if x.startswith("- ")] or v for k, v in out.items()}    # words around a list belong to the full notes
    most = {"intro": 1, "new": 5, "know": 4}
    return {k: [short(x) for x in v[:most[k]]] + (["…"] if k == "new" and len(v) > most[k] else []) for k, v in out.items()}


def short(s, most=420):
    s = re.sub(r"[;,] see (?:above|below)(?=[.;,]|$)", "", s)    # it points at a part of the notes that this page leaves out
    return s if len(s) <= most else s[:most].rsplit(" ", 1)[0] + " …"


def clean(releases):
    """Only what the page needs, of what anybody may see: published versions of the game, highest number first."""
    out = {}
    for r in releases:
        tag = str(r.get("tag_name", ""))
        if r.get("draft") is not False or not r.get("published_at") or not TAG.fullmatch(tag):
            continue
        files = [{"name": a["name"], "size": int(a["size"]), "sha256": m[1] if (m := re.fullmatch(r"sha256:([0-9a-f]{64})", a.get("digest") or "")) else ""}
                 for a in r.get("assets", []) if a.get("state") == "uploaded" and NAME.fullmatch(a["name"]) and a["name"] != PAGE]
        out[tag] = {"tag": tag, "date": datetime.date.fromisoformat(r["published_at"][:10]).isoformat(), "trial": bool(r.get("prerelease")) or "-" in tag, "files": sorted(files, key=lambda f: f["name"]), **parts(r.get("body"))}
    return sorted(out.values(), key=order, reverse=True)


def order(v):
    *n, more = TAG.fullmatch(v["tag"]).groups()
    return [int(x) for x in n], more is None, [(x.isdigit(), int(x) if x.isdigit() else 0, x) for x in re.findall(r"\d+|\D+", more or "")]


def newest(versions):
    return next((v for v in versions if not v["trial"]), None)


def kept():
    return json.loads((HERE / "list.json").read_text())


def get(url):
    ask = urllib.request.Request(url, headers={"accept": "application/vnd.github+json" if url.startswith("https://api.") else "application/json", "user-agent": "bloodcraft-website"})
    if url.startswith("https://api.github.com/") and os.environ.get("GH_TOKEN"):
        ask.add_unredirected_header("authorization", "Bearer " + os.environ["GH_TOKEN"])
    with urllib.request.urlopen(ask, timeout=20) as r:
        return json.load(r)


def fetch(get=get, wait=3):
    for n in range(3):
        try:
            all_, page = [], 1
            while len(got := get(f"{API}&page={page}")) == 100 and page < 20:
                all_ += got
                page += 1
            if versions := clean(all_ + got):
                print(f"GitHub lists {len(versions)} versions; the newest is {(newest(versions) or versions[0])['tag']}")
                return versions
            why = "it lists no version at all"
        except Exception as e:
            why = f"{type(e).__name__} {e}"
        print(f"GitHub gave no list ({why})")
        time.sleep(wait * (n < 2))
    # The copy in the repository may be older than the website, and downloads that people can see must not go away again.
    here = kept()
    try:
        live = [v for v in get(LIVE) if set(v) == set(here[0]) and TAG.fullmatch(v["tag"]) and all(NAME.fullmatch(f["name"]) for f in v["files"])]
        if live and order(live[0]) >= order(here[0]):
            print("USING THE LIST THE WEBSITE HAS NOW")
            return live
    except Exception as e:
        print(f"the website gave none either ({type(e).__name__})")
    print("USING THE COPY IN THE REPOSITORY, site/versions/list.json")
    return here


# ---- The page
def words(s):
    """One paragraph of Markdown as HTML: **strong**, *stressed*, `code` and [links](https://...). All else is text."""
    keep = []

    def put(h):
        keep.append(h)
        return f"\0{len(keep) - 1}\0"

    def link(m):
        if m[0][0] == "!":
            return m[1]
        u = urlsplit(m[2])
        safe = u.scheme == "https" and re.fullmatch(r"[A-Za-z0-9.-]+", u.netloc) and not re.search(r"[\s\"'<>\\\0]", m[2])
        return put(f'<a href="{html.escape(m[2])}">') + m[1] + put("</a>") if safe else m[1]

    s = re.sub(r"[\0-\x1f\x7f\u200e\u200f\u202a-\u202e\u2066-\u2069]", " ", s)
    s = re.sub(r"`([^`]+)`", lambda m: put(f"<code>{html.escape(m[1])}</code>"), s)
    try:
        s = re.sub(r"!?\[([^\[\]]*)\]\(([^()\s]*)\)", link, s)
    except ValueError:
        pass
    s = html.escape(s)
    s = re.sub(r"\*\*(?=\S)([^*]+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?=\S)([^*]+?)\*(?![\w*])", r"<em>\1</em>", s)
    while "\0" in s:
        s = re.sub(r"\0(\d+)\0", lambda m: keep[int(m[1])], s)
    return s


def prose(lines):
    out, inside = [], False
    for x in lines:
        item = x.startswith("- ")
        if item != inside:
            out.append("<ul>" if item else "</ul>")
            inside = item
        out.append(f"<li>{words(x[2:])}</li>" if item else f"<p>{words(x)}</p>")
    return "\n".join(out + ["</ul>"] * inside)


def size(n):
    return f"{n / 1e6:.0f} MB" if n >= 1e7 else f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(1, round(n / 1e3))} kB"


def sort(files):
    """[(system, processor, [(kind, file)])] in our order, and what fits nowhere under its own name at the end."""
    out, left = [], [f for f in files if f["name"] != SUMS]
    for start, system, cpu in SYSTEMS:
        mine = [(k, f) for end, k in KINDS for f in left if f["name"] == start + end]
        if mine:
            out.append((system, cpu, mine))
            left = [f for f in left if f not in [m[1] for m in mine]]
    return out + ([("Other files", "", [(f["name"], f) for f in left])] if left else [])


def join(names, last):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {last} " + names[-1]


def inside(v, faults, level):
    """All of one version but its number and date."""
    tag, h = v["tag"], f"h{level}"
    at = lambda f: f"{AT}/download/{tag}/{f['name']}"
    systems, out = sort(v["files"]), []
    if systems:
        out.append('<ul class="gets">')
        for system, cpu, files in systems:
            links = "".join(f'<a href="{at(f)}" aria-label="{html.escape(f"{system}, {cpu}: {kind}, {size(f['size'])}" if cpu else f"{kind}, {size(f['size'])}")}"><b>{html.escape(kind)}</b> <span>{size(f["size"])}</span></a>' for kind, f in files)
            out.append(f'<li><p class="sys">{system}</p><p class="quiet">{cpu}</p><div>{links}</div></li>')
        out.append("</ul>")
    lacks = [s for s in USUAL if s not in [x[0] for x in systems]]
    if lacks:
        out.append(f'<p class="lacks">{"This version has no downloads." if not systems else f"This version was not made for {join(lacks, "or")}."}</p>')
    wrong = [x for x in faults.get(tag, []) if isinstance(x, str)]
    more = v["new"][-1:] == ["…"]
    out.append(f'<div class="told"><div class="new">\n<{h}>What was new</{h}>\n{prose(v["intro"] + v["new"][:-1 if more else None])}\n<p><a href="{AT}/tag/{tag}">{"The rest, and the full notes" if more else "The full notes"} on GitHub</a></p>\n</div>')
    if wrong or v["know"]:
        out.append(f'<div class="wrong">\n<{h}>{"Known faults" if wrong else "Good to know"}</{h}>\n{prose(["- " + x for x in wrong] or v["know"])}\n</div>')
    out.append("</div>")
    sums = [f for f in v["files"] if f["sha256"] and f["name"] != SUMS]
    if sums:
        whole = f'<p>In a file to check with: <a href="{AT}/download/{tag}/{SUMS}">{SUMS}</a></p>' if any(f["name"] == SUMS for f in v["files"]) else ""
        out.append('<details class="sums"><summary>Check a download with SHA-256</summary>\n<ul>\n' + "\n".join(f'<li><span>{f["name"]}</span> <code>{f["sha256"]}</code></li>' for f in sums) + f"\n</ul>\n{whole}</details>")
    return "\n".join(out)


def day(v):
    d = datetime.date.fromisoformat(v["date"])
    return f'<time datetime="{v["date"]}">{d.day} {d:%B} {d.year}</time>'


def fold(v, faults):
    has = [s for s, *_ in sort(v["files"]) if s in USUAL]
    note = '<b class="tag">Trial</b>' if v["trial"] else ""
    # The place a link leads to is inside, so a browser opens the fold by itself.
    return f'''<details class="old"><summary><h3>{v["tag"][1:]}</h3> <span>{note}{day(v)}</span> <span class="for">{html.escape(", ".join(dict.fromkeys(s.split(" ")[0] for s in has)))}</span></summary>
<div class="in" id="{v["tag"]}">
{'<p class="lacks">A trial, made to find faults before the version is finished. Play it with a copy of your worlds.</p>' if v["trial"] else ""}
{inside(v, faults, 4)}
</div></details>'''


def page(versions, faults, text):
    top = newest(versions)
    ahead = [v for v in versions if v["trial"] and (not top or order(v) > order(top))]
    rest = [v for v in versions if v is not top and v not in ahead]
    want = {
        "newest": f'''<section class="newest" id="{top["tag"]}" aria-labelledby="n"><div class="wide">
<div class="number"><h2 id="n">{top["tag"][1:]}</h2><p><b class="tag">Newest</b> {day(top)}</p></div>
{inside(top, faults, 3)}
</div></section>
''' if top else "",
        "ahead": '<section class="wide olds" aria-labelledby="a"><h2 id="a">Being tried</h2>\n' + "\n".join(fold(v, faults) for v in ahead) + "\n</section>\n" if ahead else "",
        "rest": '<section class="wide olds" aria-labelledby="r"><h2 id="r">Earlier versions</h2>\n' + "\n".join(fold(v, faults) for v in rest) + "\n</section>\n" if rest else "",
    }
    return MARK.sub(lambda m: m[1] + want[m[2]] + m[4], text)


def addresses(versions):
    return {f"{AT}/download/{v['tag']}/{f['name']}" for v in versions for f in v["files"]}


def main():
    versions = fetch() if "--fetch" in sys.argv else kept()
    (HERE / "list.json").write_text(json.dumps(versions, indent=1, ensure_ascii=False) + "\n")
    f = HERE / "index.html"
    f.write_text(page(versions, json.loads((HERE / "faults.json").read_text()), f.read_text()))
    print(f"wrote site/versions: {', '.join(v['tag'] for v in versions)}")


if __name__ == "__main__":
    main()
