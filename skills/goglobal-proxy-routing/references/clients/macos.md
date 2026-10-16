# macOS: FlClash (recommended) or Clash Verge Rev

## Which file
- Apple silicon (M1–M4): FlClash `FlClash-<ver>-macos-arm64.dmg`, Verge `Clash.Verge_<ver>_aarch64.dmg`.
- Intel: FlClash `…-macos-amd64.dmg`, Verge `…_x64.dmg`.
- Not sure? Check  → About This Mac → Chip/Processor, or run `uname -m` (`arm64` = Apple silicon).

## Install checklist (human)
1. Download the dmg (official GitHub release; mirror hints in [README.md](README.md)). Verify it: `shasum -a 256 ~/Downloads/FlClash-*.dmg` and compare with `SHA256SUMS`.
2. Open the dmg and drag the app into **Applications**.
3. First launch. If **Gatekeeper** says the app "can't be opened" or the developer can't be verified:
   - Open System Settings → Privacy & Security, scroll down, and click **Open Anyway** next to the app's name. Then confirm with your Mac password or Touch ID.
   - Only if that button doesn't appear, and only for a file whose checksum you verified: `xattr -dr com.apple.quarantine "/Applications/FlClash.app"`.
4. Tell me when the app window is open.

## TUN on, System Proxy off
**FlClash**
1. Open the **Tools** page (工具) and find the virtual network card / TUN switch (虚拟网卡 / TUN). Turn it **on**.
2. macOS asks for your **administrator password** to install the helper that creates the TUN device. That prompt is expected, and only you type the password.
3. Turn **System Proxy** (系统代理) **off**.
4. Make sure the mode is **Rule** (规则).

**Clash Verge Rev**
1. Settings → System Settings. Turn on **Service Mode** (服务模式) first: click the install icon next to it and enter your password.
2. Then turn on **TUN Mode** (虚拟网卡模式) and turn **System Proxy** off.
3. Check the core version. Older bundled cores lack X25519MLKEM768, which Reality to Xray ≥ 26.9.8 needs:

   ```sh
   "/Applications/Clash Verge.app/Contents/MacOS/verge-mihomo" -v
   ```

   You need mihomo ≥ 1.19.9 built with go1.26+. Otherwise see [../clients.md](../clients.md) for replacing the core.

## Import the profile
- **FlClash:** Profiles (配置) → **+** → choose the file (`~/.config/goglobal-proxy/profile.<time>.yaml`), or a URL if you use the cfg-hub subscription. Tap it to make it current.
- **Verge:** Profiles → New → Local (or Remote) → select it.
- **Then:** S6 node selection ([flclash-selection.md](flclash-selection.md), or `scripts/select_nodes.py` for Verge).

## Post-install checks (agent, read-only)
- `python3 scripts/doctor.py --profile <profile>`:
  - System Proxy off;
  - no proxy env vars;
  - B2: direct requests exit abroad, which means TUN works.
- `scutil --proxy` should show `HTTPEnable : 0`.
- Optional: add the client to Login Items (System Settings → General → Login Items) so it starts after a reboot.
