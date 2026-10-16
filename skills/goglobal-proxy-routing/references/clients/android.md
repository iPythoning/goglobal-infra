# Android: FlClash

## Which file
- Almost all phones: `FlClash-<ver>-android-arm64-v8a.apk`.
- Very old 32-bit phones: `…-armeabi-v7a.apk`. Emulators: `…-x86_64.apk`.

## Install checklist (human)
1. Download the APK from the official GitHub release. The mirror hints in [README.md](README.md) also work in the phone's browser.
2. Open it. Android asks to allow **Install unknown apps** for your browser or file manager. Allow it for this one install, and switch it off again afterwards if you like.
3. If Play Protect warns about an unknown developer, choose **Install anyway**, but only for the official file.
4. Open FlClash and tell me when done.

## Import + VPN permission
1. Get the profile onto the phone. The easiest way is the cfg-hub subscription URL (S9) added under Profiles (配置) → **+** → URL.
   - Or transfer the yaml file over a private channel to yourself, and import it as a file.
   - Never post the profile in a group chat: it contains your passwords.
2. Press the start button. Android shows a **Connection request** ("FlClash wants to set up a VPN connection…") → **OK**. This VPN permission is Android's equivalent of TUN: all apps go through FlClash. There is no separate System Proxy to turn off.
3. Use **Rule** mode. Select the nodes as in [flclash-selection.md](flclash-selection.md). The groups are the same on the phone.
4. Optional: Settings → Battery → set FlClash to "unrestricted", so the system doesn't kill it in the background.

## Checks
- Open `https://www.cloudflare.com/cdn-cgi/trace` in the phone browser: `loc=` must not be `CN`.
- For Claude/IPPure (S8), open https://ippure.com/claude.html on the phone, too, if the user uses Claude there.
