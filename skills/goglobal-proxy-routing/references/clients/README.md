# Client guides (stage S1) and the TUN-first policy

| OS | Recommended client | Guide |
|---|---|---|
| macOS (Apple silicon / Intel) | FlClash, or Clash Verge Rev | [macos.md](macos.md) |
| Windows 10/11 | FlClash, or Clash Verge Rev | [windows.md](windows.md) |
| Android | FlClash | [android.md](android.md) |
| iOS / iPadOS | no FlClash: Clash Mi, Stash, Shadowrocket or Loon | [ios.md](ios.md) |
| Node selection after import (S6) | FlClash click-through / Verge controller API | [flclash-selection.md](flclash-selection.md), `scripts/select_nodes.py` |

**Default policy: TUN ON, System Proxy OFF, Rule mode.**
- TUN routes *every* app through the rules. That includes CLIs such as Claude Code, Codex and git, plus IDEs and apps that ignore proxy settings.
- TUN also hijacks DNS (`dns-hijack: any:53`), so there is no DNS leak.
- System Proxy only covers apps that honour it, and the proxy setting is visible to environment checks. That is why S8/IPPure flags it.
- The generated profile carries a `tun:` block (`answers.yaml → tun`). FlClash and Clash Verge Rev let their **own TUN toggle** win, so always set the toggle as described in each guide.
- Don't run two clients' TUN at the same time.

**Where to download.** Each guide lists the files to download.
- Official sources:
  - FlClash: <https://github.com/chen08209/FlClash/releases>. Each release ships a `SHA256SUMS` file.
  - Clash Verge Rev: <https://github.com/clash-verge-rev/clash-verge-rev/releases>. Releases include `.sig` signatures.
- If GitHub is slow from mainland China, you can put a GitHub accelerator in front of the release URL, e.g. `https://ghfast.top/https://github.com/...`. Alternatives are `gh-proxy.com` and `ghproxy.net`. These are **community-run, not affiliated with GitHub or the projects**, and could serve a tampered file. Use them only for files you then verify:
  - macOS: `shasum -a 256 <file>`;
  - Windows: `certutil -hashfile <file> SHA256`.

  Compare the result with the line in `SHA256SUMS` from the GitHub release page (you can open it through the accelerator too).
- Never use "cracked" or repackaged builds from forums or cloud drives.

**Agent behaviour.**
- Installing an app, granting admin/VPN permission and typing the system password are **human-only steps**. Give the checklist, then say "tell me when done", then wait.
- With computer-use you may click the client's own UI after the user has installed it. Labels differ slightly between versions: match by meaning, and ask when unsure.
- After S1: `python3 scripts/state.py set S1 verified --note "<client> <version>, TUN on"`.
