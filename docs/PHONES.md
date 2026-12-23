# Bloodcraft on phones

The same game, worlds and servers as on a computer. This page is for whoever builds it or wants to know how it differs.
**It is new and has only been tried on emulated phones so far.**

## What a phone does differently

- Drawing is OpenGL ES 3.0 with the desktop's shaders: `game/native/gl.h` and `es.c` hold every difference. `BLOODCRAFT_ES=1` makes a computer draw that way, `BLOODCRAFT_ES=2` with the least a phone may have.
- Sent to the back, the game saves, stops drawing and falls silent (`game/native/life.c`). A world you host stops with it, and guests lose touch until you return.
- A first start chooses for itself: with 6 GB of memory or more 60 frames a second and a view of 10 chunks, else 30 and 5. The picture is drawn as finely as that leaves time for. All of it can be changed under Options.
- The window may change size at any time, as when a phone is unfolded.

## What a phone can't do

- Write or build plugins, make music with the maker, or run the companion and the command line tools. A server with plugins is fine: they run there, and only what they send arrives.
- Invite codes. Join by address, or find worlds on the same network.

## Building

    tools/phone/apk                  Bloodcraft-android-arm64.apk in dist/
    tools/phone/ios sim              Bloodcraft.app for the simulator, on a Mac with Xcode
    tools/phone/try-android APK OUT  plays it on the phone `adb` sees: starts, makes a world, leaves, returns, folds
    tools/phone/try-ios APP OUT      the same in the simulator
    tools/phone/emulator newest      an emulated Android phone, on a build machine

The Android build wants `ANDROID_HOME` with platform 36 or newer and build tools 35 or newer, `ANDROID_NDK_HOME` with NDK 30 (Clang 18 in NDK 27 refuses what Blood 0.0.19 writes),
Java 17, CMake, and Blood. There is no Gradle. Without `ANDROID_KEYSTORE` it is signed with a key made on the spot: fine for trying, but an app signed with another key can't be updated in place.

`ASK=1 tools/phone/apk` makes an app that asks OpenGL after every call whether it went well and names the line where it did not. It is far too slow to play with.

`tools/phone/core_tests.py OUT` turns the core's tests into a library with C names, so a phone can run every one of them; `probe.c` runs them.
