# Clients

> Beginner install guides for iPhone/Android/Windows/macOS/Linux/OpenWrt/soft-router/TV, TUN-first policy, cfg-hub QR status and S6 selection: see [clients/](clients/README.md). This page keeps desktop client internals (paths, core replacement, test core).

## FlClash (primary, macOS)
- Profiles: `~/Library/Application Support/com.follow.clash/profiles/<id>.yaml`; providers cache in `profiles/providers/<id>/`.
- Current profile id: `currentProfileId` in `~/Library/Preferences/com.follow.clash.plist`. Importing a file creates a **new id** (a copy) — edit the current one (or both).
- **Cannot be reloaded externally**: no usable external controller; `osascript quit` returns -128. The user must re-select the profile or reopen the app. Selections persist via `profile.store-selected`.
- Keep a backup next to the profile: `<id>.yaml.bak-<tag>-<timestamp>`.

## Clash Verge Rev
- The bundled `verge-mihomo` (and `-alpha`) builds tested were **go1.22** → no X25519MLKEM768 → Reality to Xray ≥ 26.9.8 with `support-x25519mlkem768: true` fails. Check: `"/Applications/Clash Verge.app/Contents/MacOS/verge-mihomo" -v`.
- Replace with a go1.26 mihomo build (e.g. `mihomo-darwin-arm64-v1.19.x.gz`, which is built with the current Go) for **both** the app core (`Contents/MacOS/verge-mihomo`) **and** the service core used in TUN/service mode (installed by "Service Mode"; reinstall the service after replacing, or it keeps the old core). Keep the original as `*.orig-go122`. On macOS: `xattr -dr com.apple.quarantine <file>`; `codesign --force -s - <file>` if Gatekeeper complains.
- Import: Profiles → New → Local (choose the rendered yaml) or Remote (subscription URL from remote-subscription.md) → select it. If FlClash is also running, turn off Verge TUN and restore system DNS before switching back, or both will fight over TUN/DNS.

## mihomo CLI (isolated test core)
- `python3 scripts/mihomo_core.py fetch` downloads the pinned test core (SHA-256 verified, mirror fallback) into `~/.config/goglobal-proxy/bin/`; `validate.py --fetch-core` does it on demand.
- Keep a separate dir (e.g. `~/mihomo-test/`) for manual experiments.
- `interface-name: en0` (physical NIC) in the test config bypasses a running TUN so you test the real mainland path.
- Use different ports (`mixed-port`, `external-controller` on 127.0.0.1) from the live client.
- On slow GitHub networks download releases elsewhere and copy them in.
