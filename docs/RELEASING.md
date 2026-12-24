# Downloads, and the systems they are for

## A release

Write `docs/release-notes/0.2.0.md` for the people who will play it: what is new, how to get it, what isn't tried. Then push a tag such as `v0.2.0`. That is all: `.github/workflows/release.yml` builds every download, tries it, signs the Mac app, has Apple look it over, tries it again as a stranger would, and leaves a **draft** release with `SHA256SUMS.txt`. Look at the pictures kept with the run, read the draft, and publish it. A tag with a dash, such as `v0.2.0-rc.1`, goes the same way with the same notes, and is marked as a prerelease. It takes about an hour and a half, mostly on Macs without a graphics chip. The first job looks for the notes and ends the run if they are missing. It also warns when the piece of a world on the website grows other land than this release; `tools/island build TAG` makes it anew. A tag with a dash, such as `v0.2.0-rc.1`, is a trial: should one of its checks fail, the Mac app is signed and the draft made all the same, with a warning on top that not every check passed. A release needs them all.

The website follows by itself. When a release is published, changed or removed, `versions.yml` has it published again, and `tools/versions.py` writes [all versions](https://bloodcraft.app/versions/) and the downloads on the front page from GitHub's list. Drafts are never named there, a prerelease is shown as a trial, and only tags like `v0.2.0` or `v0.2.0-rc.1` count. The page takes its few lines from the notes: the first paragraph, the first five points under `## New` and the first four under `## Good to know`. A fault found later goes into `site/versions/faults.json`.

| Download | What it is |
| --- | --- |
| `Bloodcraft-linux-x86_64.AppImage`, `Bloodcraft-linux-arm64.AppImage` | One file. Make it executable and open it. |
| `Bloodcraft-linux-x86_64.tar.gz`, `Bloodcraft-linux-arm64.tar.gz` | The same as a folder. |
| `Bloodcraft-macos-arm64.dmg` | A disk image. Drag the app to Applications. |
| `Bloodcraft-web.zip` | The game as a page: the folder `play` of the website, see [WEB.md](WEB.md). Built on Linux; a release goes out without it if that fails. The website shows it only once the repository's variable `PLAY_IN_BROWSER` is `yes`. |
| `Bloodcraft-windows-x86_64-setup.exe`, `Bloodcraft-windows-x86_64.zip` | An installer, and the same as a folder. |
| `Bloodcraft-android-arm64.apk` | For phones, added by hand: see below. |
| `Bloodcraft-server-linux-x86_64.tar.gz`, `Bloodcraft-server-linux-arm64.tar.gz` | The server alone, from `tools/package-server`: [SERVER.md](SERVER.md). |

`ci.yml` does everything except signing, and needs no secrets. A pull request or a push to `main` gets its short run: the packages, the server and the tests on Linux for Intel and AMD, and nothing at all when only words or the website changed. macOS, Windows and ARM come with a release's tag, before anything is signed, or when somebody asks: `gh workflow run ci.yml --ref BRANCH`. Ask only for a reason; those machines are slow and shared with everyone. What it makes can be fetched from the run for a week; its Mac app is sealed for nobody in particular, so a Mac asks its owner to allow it.

## The app for Android

Every release has one, or the front page says "Not yet". The key that signs it is on one computer only and never on GitHub, so this is done by hand once the draft is there and before it is published. The same run has built the app and played it on two emulated phones. If that went wrong the run is red, but the draft for computers is made all the same.

    gh run download RUN -n android-to-sign -D apk                  # RUN: the number of the release's run
    APKSIGNER=.../apksigner.jar tools/phone/sign apk/Bloodcraft-android-arm64.apk Bloodcraft-android-arm64.apk KEYS
    gh release download TAG -p SHA256SUMS.txt && sha256sum Bloodcraft-android-arm64.apk >> SHA256SUMS.txt
    gh release upload TAG Bloodcraft-android-arm64.apk SHA256SUMS.txt --clobber

Take `Bloodcraft-android-arm64.apk` and not `trying.apk`, which anybody with a cable can look into. `sign` ends with an error if a file inside changed. The certificate must be the one in [PHONES.md](PHONES.md), or nobody can update. The number by which Android tells newer from older comes from the tag (`tools/phone/number`), so each release's tag has to be higher than the last one's.

## How they are made

`tools/package` makes a folder and a `.tar.gz` for the system it runs on. The rest starts from that folder: `tools/release/appimage` makes the AppImage, and `tools/release/mac-dmg` the disk image. `tools/release/try` takes any of them and plays it: a new world, building, plugins, a picture, stopping, starting again, and joining over real sockets. `tools/release/mac-prove` installs the Mac app and opens it with a window. It is for a computer nobody uses. `tools/release/try-server` starts the server's package with nothing of the build near it, joins it with the finished game, builds something, and sees that it is there after a restart.

The Linux packages are built in Debian 11, set up by `tools/release/debian`, so they start on any system with glibc 2.31 (2020) or newer. SDL3 (`tools/release/sdl`), Blood (`tools/fetch-blood`), tailcat (`tools/fetch-tailcat`) and the AppImage runtime are downloaded from their makers' releases and checked against sums kept in those files. To move to a new version, change the number and the sum together.

**tailcat** has no Mac download, so `tools/release/tailcat` builds it from one pinned commit, with one pinned version of Go and modules checked by Go's public list. The result is the same to the last byte on any computer, so its sum is pinned as well: a Linux computer with `tools/release/tailcat --for darwin/arm64 DIR` makes the very file the Mac job does. On Windows `tools/release/windows-tailcat.ps1` takes its makers' release. `tools/release/far-try` then hosts and joins by code on the finished download, with a relay of its own so that nothing leaves the computer; `far-try GAME BCRAFT OUT direct` goes through Tailscale's, and is for trying by hand.

Build in a folder whose name says nothing about you. `tools/package` refuses to pack anything that has a home folder in it.

**The AppImage** begins with a few lines of ours, `tools/release/appimage.c`. Where a computer has no FUSE, they unpack the game to a private temporary folder and remove it afterwards. `Bloodcraft.AppImage bcraft ...` is the command line tool, and `Bloodcraft.AppImage desktop` puts the game in the application menu.

**The Mac app** carries everything it needs. Worlds and settings are in `~/Library/Application Support/Bloodcraft`. The command line tool is inside: `/Applications/Bloodcraft.app/Contents/Resources/bcraft`. How the disk image's window looks is in `tools/release/dmg/DS_Store`, which the Finder wrote. To change it, delete that file, edit `tools/release/dmg/arrange` or `ground.svg`, and take the new file from the run's `dmg-look`.

## Signing for the Mac

Only the job `sign` in `release.yml` sees a secret, and only for a tag: the secrets are in the GitHub environment `release`, which no branch may use. It runs Apple's own tools and the scripts in `tools/release`, nothing downloaded.

| Secret | What it is |
| --- | --- |
| `APPLE_DEVELOPER_ID_P12` | the "Developer ID Application" certificate with its key and Apple's intermediate certificate, as a `.p12` in base64 |
| `APPLE_DEVELOPER_ID_PASSWORD` | the password of that file |
| `APPLE_API_KEY_P8` | an App Store Connect API key, in base64 |
| `APPLE_API_KEY_ID`, `APPLE_API_ISSUER_ID` | which key it is, and whose |

If one is missing, or the certificate has less than 30 days left, the job stops and says so. Nothing unsigned is ever passed off as signed.

Every program in the app is sealed from the inside out under the hardened runtime. The game has one exception, `com.apple.security.cs.disable-library-validation`. Without it a program loads only libraries signed by the same team, and a plugin you write is compiled on your own Mac. Nothing else is asked for: the game makes no code while it runs, and what catches a crashing plugin (stacks and signals of its own) needs no exception.

### Renewing the certificate

1. Make a key and a certificate signing request: `openssl req -new -newkey rsa:2048 -nodes -keyout id.key -out id.csr -subj "/CN=Bloodcraft"`.
2. At <https://developer.apple.com/account/resources/certificates>, add a **Developer ID Application** certificate (G2) from that request, and download it. Only the account's owner can.
3. Get Apple's intermediate certificate "Developer ID - G2" from <https://www.apple.com/certificateauthority/>.
4. Turn both into PEM (`openssl x509 -inform der -in FILE.cer -out FILE.pem`) and pack them: `openssl pkcs12 -export -legacy -inkey id.key -in cert.pem -certfile intermediate.pem -out id.p12`. Without `-legacy`, a Mac can't read what newer versions of OpenSSL write.
5. Replace the two secrets: `base64 -w0 id.p12 | gh secret set APPLE_DEVELOPER_ID_P12 --env release`, and `gh secret set APPLE_DEVELOPER_ID_PASSWORD --env release`.
6. Keep the key somewhere safe and delete the files. Apps signed before go on working: the seal has a time stamp.

## What is Linux and what is macOS

Both use the same code. `game/native/port.h` has the few calls that macOS spells differently, and `game/package.blood` says what to link. macOS stops at OpenGL 4.1, so anything newer than 3.3 needs a way round it, as in `arena.c` and `pelt.c`; ask for such a call with `SDL_GL_GetProcAddress` and never by name, or the game won't link there. No shader may use more than 16 textures.

## Windows

Two downloads: `Bloodcraft-windows-x86_64.zip`, a folder that runs where it is, and `Bloodcraft-windows-x86_64-setup.exe`, which installs the same folder for one person without an administrator. `tools/release/windows.ps1` gets a build machine ready, `windows-package.ps1` makes both, and `windows-try.ps1` plays them on a computer that never saw the source.

**The compiler.** Blood 0.0.19 has no Windows download. Its makers build, install and test one in their own workflow, and `windows.ps1` takes exactly that file, checked against the sum in the script. GitHub deletes it on 21 January 2027. Our workflow keeps a checked copy in its cache, but a cache unused for a week goes away. Blood is under MIT, so before that date somebody with the right to make releases here should put the file, with Blood's licence and notices that are inside it, into a pre-release named `blood-0.0.19-windows`; the script looks there first. When Blood publishes a release with a Windows archive, change the address and the sum. Players need the compiler only to write plugins.

**The code.** `game/native/port_win.c` gives Windows the Unix calls the other C files use: sockets, files, helpers, clocks. `bcraft` links it too. So there is one path through the game, not two. `gl_win.c` looks up every OpenGL call after 1.1 when the game starts. `start_win.c` does what the script `Bloodcraft` does elsewhere: it readies `%LOCALAPPDATA%\Bloodcraft` before `main`. Started without a console, the game runs as a second copy whose words go to `last-run.txt`, and the first shows a message if that one stops unexpectedly. `tools/windows_names.py` says on any system, in a second, whether a call in that list or the Windows half of a function is missing. `tools/other_systems.py` compiles all our C as Windows, a Mac and an iPhone would, on Linux or a Mac, in a few seconds, and looks for every name it asks for in the lists of those systems' libraries. `tools/x check` runs both. With `--blood`, which is `tools/x others` and part of `tools/x all`, Blood also translates the game and `bcraft` for Windows and the Mac. The headers come out of Zig's compiler, fetched once and checked against a sum. So what GitHub's machines still tell is how the game behaves there, not whether it builds. Android is read too when `ANDROID_NDK_HOME` is set.

**Plugins.** Each runs on a fiber, a stack of its own (`plug_win.h`). A crash is caught before anything else sees it, and an endless loop is ended by a second thread that points the game's thread elsewhere. That is done only while the thread is in the plugin's own code, because inside Windows it may hold a lock the game needs. A plugin stuck inside Windows for ten seconds ends the game with a message, and the world is as it was last saved.

**What differs.** A helper of your own, such as a companion, is a program with arguments and not a line for a shell. To end a server that has no window from a script, see `port_on_end` in `port_win.c`.

### Signing

Nothing is signed yet, so SmartScreen shows "Windows protected your PC" until enough people have run that exact file. No way of signing removes this on the first day: Microsoft says it goes once a file has been downloaded often enough. A signature lets that trust pass from one version to the next, and shows who made the file. As of December 2026:

| Way | Cost | Who | Shown as the publisher |
| --- | --- | --- | --- |
| [SignPath Foundation](https://signpath.org/terms) | nothing | Open source with an OSI licence, already released and maintained, no closed parts but system libraries. Builds must come from the repository by workflow, everyone needs two-factor sign-in, a person approves each release, and the site must have a page "Code signing policy" with a line of credit | SignPath Foundation |
| [Azure Artifact Signing](https://learn.microsoft.com/azure/artifact-signing/quickstart) | $9.99 a month | A person must live in the USA or Canada and prove who they are; organisations from more countries. Needs a paid Azure account | the person's legal name |
| [Certum, open source](https://shop.certum.eu/open-source-code-signing-on-simplysign.html) | €49 a certificate, in the cloud; at most 459 days | One person with an identity check. Signing asks for a code from a phone, so a workflow can't do it alone | "Open Source Developer" and the person's name |

An ordinary certificate from another company costs several times that. Whatever is chosen, both programs, the compiled plugins and the installer have to be signed, in that order.
