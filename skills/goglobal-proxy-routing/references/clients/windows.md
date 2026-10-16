# Windows 10/11: FlClash (recommended) or Clash Verge Rev

## Which file
- Most PCs: FlClash `FlClash-<ver>-windows-amd64-setup.exe`. Use `…-arm64-setup.exe` for Windows-on-ARM (Surface Pro X / Snapdragon).
- Verge: `Clash.Verge_<ver>_x64-setup.exe`. Choose `…_fixed_webview2-setup.exe` only if the normal installer complains about WebView2.
- Check: Settings → System → About → System type.

## Install checklist (human)
1. Download the installer (official GitHub release; mirror hints in [README.md](README.md)). Verify it in PowerShell with `certutil -hashfile $env:USERPROFILE\Downloads\FlClash-*-setup.exe SHA256`, and compare with `SHA256SUMS`.
2. Run it. **SmartScreen** may show "Windows protected your PC". Click **More info** → **Run anyway**, but only for a file you verified.
3. **UAC** ("Do you want to allow this app to make changes?") → **Yes**. That is the installer asking for admin rights.
4. Tell me when the app window is open.

## TUN on, System Proxy off
**FlClash**
1. Open **Tools** (工具) and turn on the virtual network card / TUN switch (虚拟网卡 / TUN).
2. TUN needs administrator rights. Accept the **UAC** prompt. If the app asks to restart as administrator or to install its helper/service, allow it.
3. Turn **System Proxy** off. Use **Rule** mode.

**Clash Verge Rev**
1. Settings → System Settings → **Service Mode** → install (UAC → Yes).
2. Then turn on **TUN Mode** and turn **System Proxy** off.
3. Without Service Mode, TUN fails or needs the app to run as administrator every time.

## Notes
- Windows orders DNS by interface. The profile's `strict-route: true` adds firewall rules so DNS can't leak around TUN. If LAN shares, printers or a VM stop working, set `tun.strict_route: false` in answers.yaml and rebuild.
- Third-party antivirus may block the TUN driver (wintun). Allow it, or ask the user to whitelist the client.
- Windows needs no bash. Every check is a Python script:
  - `py -3 scripts\doctor.py --profile <profile>`
  - `py -3 scripts\validate.py <profile> <values.env> --fetch-core`
- PowerShell commands for chat-only users are in [../install.md](../install.md).

## Import + post-install checks
- Same as macOS: Profiles → + → file or URL → select. Then S6 ([flclash-selection.md](flclash-selection.md) / `select_nodes.py` for Verge).
- `doctor.py` should show:
  - "System Proxy off (Windows Internet Settings ProxyEnable)";
  - no proxy env vars;
  - direct path exits abroad.
