# Bloodcraft on phones

The same game, worlds and servers as on a computer. This page is for whoever builds it or wants to know how it differs.
**It is new. It has been played on emulated phones and on one real device, an AYN Odin 3 Portal.**

## Putting it on an Android phone

It wants Android 9 or newer on a 64-bit ARM processor, which nearly every phone of the last years has. The file is `Bloodcraft-android-arm64.apk`, beside the [other downloads](https://github.com/nearbycoder/bloodcraft/releases/latest).

1. An earlier trial from before 0.2.1 has to be removed first, and its worlds go with it. It was signed with another key.
2. Open the file on the phone. Android asks once whether the browser or file manager you opened it with may install apps: allow it, then go back and choose Install. Play Protect may add that it doesn't know the maker.
3. Later versions install over this one, and the worlds stay. An older version doesn't install over a newer one.

Removing the app removes its worlds. They are not part of Google's backup.

The app is signed by hand with a key that is on one computer only. `apksigner verify --print-certs` shows this SHA-256 of its certificate for a file that comes from us:

    c31b0498a9295834ebda984cdf071d791f1194ba341a8a577740a9effa9b1820

A controller works by Bluetooth or USB and can come and go while you play. Its buttons are those of the desktop, under Settings.

**There is nothing for iPhone yet.**

## What a phone does differently

- Drawing is OpenGL ES 3.0 with the desktop's shaders: `game/native/gl.h` and `es.c` hold every difference. `BLOODCRAFT_ES=1` makes a computer draw that way, `BLOODCRAFT_ES=2` with the least a phone may have.
- Drawing chips differ in what they get wrong, and most say nothing. So at each start the game paints a picture of four colors, copies it about and reads it back (`ha_check` in `game/native/art.c`, some 10 ms). What comes out wrong is done another way from then on, in the worst case with plain pictures mixed on the processor. `BLOODCRAFT_SPOIL` makes such faults on purpose, and `python3 tests/play/painters.py` plays through all of them.
- Known of Adreno chips: a shader that asks for `GL_EXT_blend_func_extended` may draw into one picture only, so only glass asks for it. And a blit into a layer of an array lands on the first layer; `es.c` copies in other ways.
- Something looks wrong on a phone? Options, Display has a report at the end to copy or share: the phone, its chip and what the check found, with no names and no worlds in it.
- Sent to the back, the game saves, stops drawing and falls silent (`game/native/life.c`). A world you host stops with it, and guests lose touch until you return.
- A first start chooses for itself: with 6 GB of memory or more 60 frames a second and a view of 10 chunks, else 30 and 5. The picture is drawn as finely as that leaves time for. All of it can be changed under Options.
- From what Android calls severe heat on, the game does with less by itself: 60 pictures a second at most, and if two minutes of that don't help, a coarser picture as well. It says so once, and gives everything back step by step when the phone has cooled. What you chose under Options stays as it is. `BLOODCRAFT_HEAT=3` makes a computer say it is that hot.
- The window may change size at any time, as when a phone is unfolded.

## What a phone can't do

- Write or build plugins, make music with the maker, or run the companion and the command line tools. A server with plugins is fine: they run there, and only what they send arrives.
- Invite codes. Join by address, or find worlds on the same network.

## Building

    tools/phone/apk                  Bloodcraft-android-arm64.apk in dist/, and trying.apk for `try-android`
    tools/phone/ios sim              Bloodcraft.app for the simulator, on a Mac with Xcode
    tools/phone/ios phone            the same for a real iPhone, unsigned
    tools/phone/try-android APK OUT  plays it on the phone `adb` sees: starts, makes a world, leaves, returns, folds, with a made-up controller
    tools/phone/try-ios APP OUT      the same in the simulator
    tools/phone/emulator newest      an emulated Android phone, on a build machine

The Android build wants `ANDROID_HOME` with platform 36 or newer and build tools 35 or newer, `ANDROID_NDK_HOME` with NDK 30, the one our builds are made with,
Java 17, CMake, and Blood. There is no Gradle. `BLOODCRAFT_VERSION=0.2.1-rc.1` names the version, and `tools/phone/number` turns it into the number by which Android tells newer from older. Without `ANDROID_KEYSTORE` it is signed with a key made on the spot: fine for trying, but an app signed with another key can't be updated in place.

The app for iPhones wants iOS 17.4 or newer, because Blood waits on threads there with calls that came with it.

`ASK=1 tools/phone/apk` makes an app that asks OpenGL after every call whether it went well and names the line where it did not. It is far too slow to play with.

`tools/phone/core_tests.py OUT` turns the core's tests into a library with C names, so a phone can run every one of them; `probe.c` runs them.

## TestFlight

`.github/workflows/testflight.yml` builds `main` for iPhones, signs it and sends it to Apple. It only runs when someone starts it. The building happens in `iphone.yml`, which sees no secret; the signing job builds nothing, and has its secrets from the GitHub environment `testflight`, which only `main` may use. `tools/phone/ios-check` looks for what Apple refuses, and `tools/phone/ios-rehearse` tries the signing with a certificate worth nothing.

| Secret | What it is |
| --- | --- |
| `APPLE_DISTRIBUTION_P12`, `APPLE_DISTRIBUTION_PASSWORD` | the "Apple Distribution" certificate with its key and Apple's intermediate certificate, as a `.p12` in base64, and the password of that file |
| `APPLE_PROFILE` | the App Store profile of `app.bloodcraft.game`, in base64 |
| `APPLE_API_KEY_P8`, `APPLE_API_KEY_ID`, `APPLE_API_ISSUER_ID` | an App Store Connect team key of the role **Developer**, in base64, which key it is, and whose |

The first three come from `tools/phone/ios-papers`, run on your own computer with a second team key of the role **App Manager**. That one never goes to GitHub, and can be withdrawn as soon as the script is done. The certificate lasts a year: then make such a key again, run the script with a new folder, and replace the three secrets.
