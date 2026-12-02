# Install the Skill, and the China bootstrap (stage S0)

## 1. Primary: the GitHub-hosted package (one source)
Package, checksum, and the install scripts live in this repository and are served by GitHub Pages: **https://ipythoning.github.io/goglobal-infra/downloads/** — one source of truth, no separate host to keep in sync.

If your network cannot reach GitHub, download the tarball on another machine and install from the file with `--file` (see §3); the checksum below still applies.

macOS / Linux / WSL:
```sh
curl -fsSL https://ipythoning.github.io/goglobal-infra/downloads/install.sh | sh
curl -fsSL https://ipythoning.github.io/goglobal-infra/downloads/install.sh | sh -s -- --agent all      # claude | agents | all
```
Windows PowerShell:
```powershell
irm https://ipythoning.github.io/goglobal-infra/downloads/install.ps1 | iex
$env:GGPR_AGENT='all'; irm https://ipythoning.github.io/goglobal-infra/downloads/install.ps1 | iex
```
- `install.sh` / `install.ps1` only download `goglobal-proxy-skill.tar.gz` + `.sha256`, verify SHA-256, extract to a temp dir and copy `skills/goglobal-proxy-routing` into the skill dir. They run nothing else. Read them first if you like: `https://ipythoning.github.io/goglobal-infra/downloads/install.sh`.
- `--agent claude` → `~/.claude/skills/` (`$CLAUDE_CONFIG_DIR/skills` if set). `--agent agents` → `~/.agents/skills/` (Codex, Cursor, OpenCode, GitHub Copilot, generic). `--agent all` → both. Without the flag it asks, or installs to both when there is no terminal.
- An existing copy is moved to `~/.config/goglobal-proxy/skill-backups/`, outside the skill dir, so agents never load two copies. Nothing is deleted.
- Pin a version: `--version v2026.12.02` (files at `https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/`). Require an exact hash: `--sha256 <hex>`.
- Files: `https://ipythoning.github.io/goglobal-infra/downloads/latest/goglobal-proxy-skill.tar.gz` and `https://ipythoning.github.io/goglobal-infra/downloads/latest/goglobal-proxy-skill.tar.gz.sha256`.
- **Agent-driven install:** paste this to your agent: download `https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz`, verify SHA-256 `ff31e98b4e3d16ca0e42982322f19791335d7d9ef55e36ad75e98bf952f70cfc`, copy only `skills/goglobal-proxy-routing` into the skill dir, run nothing else, then start at S0.

## 2. Alternative: the `skills` installer (GitHub + npm)
macOS / Linux:
```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing --global --agent <id> --copy --yes
```
Windows PowerShell (no WSL needed):
```powershell
$env:DO_NOT_TRACK='1'; npx --yes skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing --global --agent <id> --copy --yes
```
- `DO_NOT_TRACK=1` (or `DISABLE_TELEMETRY=1`) turns off the installer's anonymous telemetry.
- `--copy` copies the files instead of symlinking them.
- `--global` installs for your user rather than for one project.
- Several agents at once: `--agent claude-code codex`.

**Verified details** (vercel-labs/skills, npm `skills@1.7.2`, source commit `13e4063`, checked 2026-10-16):
- `--agent` ids come from its `src/agents.ts`.
- The installer finds this Skill at `skills/goglobal-proxy-routing/SKILL.md` in the goglobal-infra repo layout. It also finds it in a local copy of this bundle.
- Agents whose project dir is `.agents/skills` ("universal" agents) all share one global copy in `~/.agents/skills/`.

| Agent | `--agent` id | Global install dir (what the installer writes) | How to invoke |
|---|---|---|---|
| Claude Code | `claude-code` | `~/.claude/skills/goglobal-proxy-routing` (`$CLAUDE_CONFIG_DIR/skills` if set) | "用 goglobal-proxy-routing 带我配置" (the skill is picked up automatically; recent versions also list it under `/`) |
| Codex | `codex` | `~/.agents/skills/goglobal-proxy-routing` | `$goglobal-proxy-routing …` |
| Cursor | `cursor` | `~/.agents/skills/goglobal-proxy-routing` (shared universal dir) | ask in chat: "use the goglobal-proxy-routing skill" |
| OpenCode | `opencode` | `~/.agents/skills/goglobal-proxy-routing` (shared) | ask to use the skill |
| GitHub Copilot | `github-copilot` | `~/.agents/skills/goglobal-proxy-routing` (shared) | ask to use the skill |
| Grok Build | `grok` | `~/.grok/skills/goglobal-proxy-routing` | ask to use the skill |
| OpenClaw | `openclaw` | `~/.openclaw/skills/goglobal-proxy-routing` | ask to use the skill |
| China-reachable agents for S0 | `trae-cn`, `qwen-code`, `kimi-code-cli`, `lingma`, `codebuddy`, `iflow-cli`, `qoder-cn` | per agent (installer prints it) | ask to use the skill |
| Any other / generic | `universal` | `~/.agents/skills/goglobal-proxy-routing` | point the agent at `SKILL.md` (e.g. from `AGENTS.md`) |

Without `--agent`, the installer auto-detects installed agents and may ask questions. With `--agent … --yes`, it doesn't.

## 3. China bootstrap: nothing works yet
Order matters. Get a working connection first, then the agent and Skill, then the rest.

1. **Temporary connection.** Buy a temporary airport through the author's link. The S2 list in [recommendations.yaml](recommendations.yaml) is reachable from mainland China and takes Alipay/WeChat:
   - 快车机场;
   - or VPN07 for the simplest app-only option.

   Install a client (FlClash; [clients/](clients/README.md)) and import the airport subscription URL. That's enough to reach GitHub. The Skill itself doesn't need it: the download page in section 1 usually opens without a proxy.
   Run `python3 scripts/setup_wizard.py --recommend no_airport` if the Skill is already on disk. It prints the links plus a purchase checklist.
2. **An agent that works from China** until the proxy is in place:
   - Trae CN, Qwen Code, Kimi Code CLI, Lingma, CodeBuddy, iFlow CLI or Qoder CN (with a domestic model);
   - or any cloud agent that only hands back commands.

   Switch to Claude Code etc. after S7, when the residential route is verified.
3. **Mirrors for tooling.** These are official university / company mirrors, widely used in China:
   - npm (the installer itself):
     - shell: `npm_config_registry=https://registry.npmmirror.com DO_NOT_TRACK=1 npx --yes skills add …`
     - PowerShell: `$env:npm_config_registry='https://registry.npmmirror.com'`.

     The registry mirror only fetches the installer. `skills add iPythoning/goglobal-infra` still clones from GitHub. If GitHub fails, use the offline package (step 4).
   - Python (PyYAML):
     - `python3 -m pip install pyyaml -i https://pypi.tuna.tsinghua.edu.cn/simple`
     - or `-i https://mirrors.aliyun.com/pypi/simple/`
     - Windows: `py -3 -m pip install pyyaml -i https://pypi.tuna.tsinghua.edu.cn/simple`.
   - mihomo test core: `python3 scripts/mihomo_core.py fetch`. It tries GitHub, then GitHub accelerators, and checks a pinned SHA-256 before unpacking.
4. **Offline package** (no GitHub at all). Get `goglobal-proxy-skill.tar.gz` plus its `.sha256`:
   - from the download page: `https://ipythoning.github.io/goglobal-infra/downloads/latest/goglobal-proxy-skill.tar.gz` (+ `.sha256`), then `sh install.sh --file ./goglobal-proxy-skill.tar.gz --sha256 <hex> --agent all` (PowerShell: `& ./install.ps1 -File .\goglobal-proxy-skill.tar.gz -Sha256 <hex> -Agent all`);
   - optional after GitHub is restored, the GitHub release asset:
     `https://github.com/iPythoning/goglobal-infra/releases/download/goglobal-proxy-routing-v2026.12.02/goglobal-proxy-skill.tar.gz`
     (and `….tar.gz.sha256`; open it through an accelerator below if GitHub is blocked, then verify);
   - or from someone who has it, a USB stick, or a share page made with `scripts/share_page.py`.
   - Verify:
     - macOS: `shasum -a 256 -c goglobal-proxy-skill.tar.gz.sha256`;
     - Linux: `sha256sum -c`;
     - Windows: `certutil -hashfile goglobal-proxy-skill.tar.gz SHA256` and compare.
   - Extract: `tar xzf goglobal-proxy-skill.tar.gz`. Windows 10+ has `tar` built in.
   - Install from the local folder (the installer accepts paths):
     ```sh
     DO_NOT_TRACK=1 npx --yes skills add ./goglobal-proxy-skill --skill goglobal-proxy-routing --global --agent <id> --copy --yes
     ```
     Or copy `goglobal-proxy-skill/skills/goglobal-proxy-routing` into the agent's skill dir from the table above.
5. **GitHub file mirrors (trust warning).**
   - **jsDelivr** (`https://cdn.jsdelivr.net/gh/iPythoning/goglobal-infra@goglobal-proxy-routing-v2026.12.02/skills/goglobal-proxy-routing/SKILL.md`) is a large public CDN that serves single repo files. It is pinned to the release tag, not `main`. It can't serve a whole folder or the release tarball, so use it to read SKILL.md / install.md, and get the tarball from the release asset.
   - **GitHub accelerators** (`ghfast.top`, `gh-proxy.com`, `ghproxy.net`: prefix + original GitHub URL) are community-run proxies with no affiliation to GitHub. They could alter what they serve. Only use them for files you then verify against a SHA-256 obtained separately, e.g. the `.sha256` from the release page or from the person who shared the package. A branch zip (`archive/refs/heads/main.zip`) has no fixed checksum, so prefer the release tarball.

Record S0 with `python3 scripts/state.py caps --os <os> --agent <name> …` and `state.py set S0 verified`.

## 4. Share the offline package (optional)
`python3 scripts/share_page.py --tarball goglobal-proxy-skill.tar.gz [--url <where you host it>] -o share/` writes a static `index.html`. The default download link is the download page's latest tarball (`https://ipythoning.github.io/goglobal-infra/downloads/latest/goglobal-proxy-skill.tar.gz`):
- the SHA-256;
- the verify and install commands above;
- the referral links from recommendations.yaml (with the disclosure);
- a QR code, when the optional `qrcode` Python package is installed.

Host it on any static host you control. It contains no secrets. It must never contain profiles or values.
