---
name: goglobal-proxy-routing
description: Guide a user (including a complete beginner in mainland China) step by step, resumably, from nothing to a verified mihomo (FlClash / Clash Verge Rev) setup. Claude and every AI service, LinkedIn and payments are pinned to one US static-residential IP. ChatGPT runs on a fixed US VPS. Social and e-commerce get account-safe exits (TikTok never HK), and DNS is leak-free. The guide covers purchases via the author's referral links, optional own-VPS deploy (VLESS+Reality, optional Hysteria2) with a read-only pre-check and explicit approval, and automated checks plus the IPPure acceptance test. Placeholders only. It never guarantees an account will not be banned.
---

# GoGlobal proxy routing (staged, resumable, any agent)

**What this does.** The agent walks the user through stages **S0–S9**, **one question at a time**. Progress lives in `~/.config/goglobal-proxy/state.json`, so any agent can resume later. Run `python3 scripts/state.py status` first on every (re)start.

Everything private stays in **`~/.config/goglobal-proxy/`** (override with `$GGPR_HOME`), never in this skill dir or a git tree. The scripts refuse those locations. Owner-only permissions apply: 0700 dirs and 0600 files, NTFS ACLs on Windows. The private files are:
- `answers.yaml`, `values.env`, `state.json`
- `vps/<name>/connection.json`, `keys/`, `cfg-hub/`
- `reports/`, `profile.*.yaml`

**Honesty rule.** Nothing here guarantees an account will not be banned. Report each item as *verified*, *failed* or *not exercised*, and never claim more than you actually ran.

Default layout: 9 visible groups and hidden region pools.
- The groups are `🚀 默认代理`, `🏠 美国住宅`, `🤖 ChatGPT`, `🔍 Google`, `🌐 社媒电商`, `📺 国外媒体`, `✈️ 通讯`, `🛠️ 开发者` and `🔧 手动选节点`.
- Optional 10th group `₿ 加密` (`modules.crypto: true`): non-custodial on-chain tooling only (wallets, RPCs, explorers, market data, DEX frontends whose terms do not exclude mainland China). Default 🇯🇵 日本·稳定; never HK/CN (FAIL). Exchanges, Polymarket and CN-excluding frontends (Jupiter, GMGN, Photon) are never put in it or any special group — `check_invariants.py` rule 10.
- All names are configurable in `answers.yaml → group_names`. Every script reads them via `--answers`.

**Two layout models (choose explicitly, never mix silently).**
- **Strict residential (default, what this Skill generates):** every AI / LinkedIn / payment host exits one residential IP; no airport in those groups. All invariants below apply unchanged.
- **Observed usable layout (2026-12 baseline, updated 2026-12-16):** Claude / Gemini / ChatGPT each get their own `select`, residential paths first and airport candidates after, plus a visible `🎬 4K流媒体` group (YouTube / googlevideo, QUIC blocked, `⚡ 4K高速自动` head and region pools) and an explicit `📋 全部节点` candidate pool. Payments are split: Stripe → default proxy, hCaptcha / Turnstile / PayPal → static residential (note the same-exit caveat in baseline §5). It trades account-safety strictness for "works now, verify item by item". See `references/live-baseline-2026-12.md`.
  If the user asks for the observed layout, state plainly that it relaxes invariants 1 and 2, record the decision, and keep that file's acceptance checklist mandatory. Never present it as equivalent to the strict model.

## Hard invariants (never relax without the user's explicit decision)

1. **The residential group** (`group_names.residential`) contains only lines that exit at the single US static-residential IP:
   - a client chain to the residential SOCKS5/HTTP, through an own node or an airport pool via `dialer-proxy`, or
   - a server-side relay node `role: residential_relay`, including nodes deployed by `vps_wizard.py`.

   No airport, auto or DIRECT. It carries:
   - Claude/Anthropic and **every AI/LLM service with its dependent domains**;
   - LinkedIn;
   - payments/banking;
   - IP-check sites.
2. **ChatGPT/OpenAI** uses a self-hosted VPS with a fixed IPv4. The airport backup is hidden and excludes Hong Kong. Stripe/PayPal rules come **before** `RULE-SET,openai`. QUIC/UDP 443 to OpenAI, Claude and Google-auth is rejected.
3. **LinkedIn** goes to residential.
4. **DNS:**
   - Foreign names use DoH through the residential group (`#<residential>`).
   - Domestic DoH is used only for the CN / private rule sets (`rule-set:routing-cn-domain,routing-private-domain`; no geodata).
   - `respect-rules: true`, no `fallback`, `ipv6: false`.
5. **TikTok never exits in HK**, nor via exits it misdetects (`constraints.tiktok_forbidden_filters`).
6. No AI host may first-match a url-test/fallback/load-balance/airport-provider/DIRECT path. The catalog is `references/ai-services.yaml`.
7. Never do any of the following without explicit permission:
   - stop or restart the user's client, or close connections;
   - change a server;
   - spend money.

   FlClash cannot be reloaded externally, so the user reapplies the profile.
8. Secrets never go into `state.json`, answers, logs or the repo. Secret entry follows the user's chosen **secret mode** (below).

## Before S0: capability detection and secret mode (ask once, store with `state.py`)

1. **Capability tier.** Detect it and say it back. Record it with `state.py caps --os macOS --shell yes --files yes --computer-use no --chat-only no --agent <name>`.

| tier | how you work |
|---|---|
| **chat-only** (no tool access to the user's machine) | Give **one copy-paste command block at a time**. Ask the user to paste back only the non-secret result lines (`OK`/`FAIL`/`GG_…` markers). Never ask them to paste config files. |
| **shell** | Explain what a command does, get consent, run it, and summarise the result. Read-only commands may be batched after one consent. Every change still needs its own "yes". |
| **computer-use** | You may also click through GUIs: client import, provider dashboards, the IPPure page. Payment, login, CAPTCHA and 2FA screens are **human-only**: hand over and wait. |

2. **Secret mode.** Ask once, then record it with `state.py choose secret_mode=strict|convenience`.
   - **strict (default):** the user types secrets only into a hidden prompt in their own terminal, or into a private file you generated, edited by them in a text editor. The options are:
     - `setup_wizard.py` (hidden input);
     - `vps_wizard.py template` → the user edits → `vps_wizard.py intake --from-file` (the file is deleted after intake);
     - `vps_wizard.py intake --prompt`.

     You never see the values.
   - **convenience:** only after saying this warning verbatim in their language: *"Pasting a password or subscription link into this chat means it is stored in the agent's conversation history/logs, possibly on a third-party server. Strict mode avoids that. Continue?"* Then you may write what they paste straight into the private files: pipe JSON to `scripts/vps/network.py configure` or use `private.merge_env`. Never echo it back. Offer strict mode again for rotation later.

**Human-only checkpoints.** For payment, account sign-up, provider console, CAPTCHA, 2FA, installing an app with admin rights, or pressing "apply" in the client:
- give a short **checklist**;
- say *"tell me when done"*;
- **stop and wait.** Never assume it happened.
- After the user confirms, run the matching read-only check and record the result with `state.py set <S#> verified|failed`.

## Stages (one question at a time; `state.py next` tells you where you are)

**S0 – Install and China bootstrap (no proxy yet).** Details: [install.md](references/install.md).
- **Installing the Skill (primary, GitHub-hosted, single source):** https://ipythoning.github.io/goglobal-infra/downloads/
  - macOS/Linux: `curl -fsSL https://ipythoning.github.io/goglobal-infra/downloads/install.sh | sh -s -- --agent claude|agents|all`.
  - PowerShell: `irm https://ipythoning.github.io/goglobal-infra/downloads/install.ps1 | iex` (`$env:GGPR_AGENT='all'` first to skip the question).
  - The scripts only download, verify SHA-256, extract and copy the skill folder. Old copies go to `~/.config/goglobal-proxy/skill-backups/`.
  - Package and scripts are served by GitHub Pages; if GitHub is unreachable, use `--file` with an offline tarball (checksum still applies).
- **Alternative (GitHub + npm):** `DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing --global --agent <id> --copy --yes` (PowerShell: `$env:DO_NOT_TRACK='1'; npx …`). Agent ids and dirs checked against skills@1.7.2.
- **Nothing reachable yet:** follow this order.
  1. Buy a temporary airport through the S2 link (domestic-reachable, Alipay/WeChat).
  2. Install the client (S1) and import the airport.
  3. Then install the agent and the Skill. (The GitHub-hosted package is one more thing to fetch; a mirror copy is fine as long as the SHA-256 matches.)
- **Agent:** until the proxy works, use a China-reachable agent (Trae CN, Qwen Code, Kimi Code CLI, Lingma, CodeBuddy, iFlow CLI, Qoder CN) or chat-only mode.
- **Mirrors:**
  - npm `https://registry.npmmirror.com`;
  - pip `https://pypi.tuna.tsinghua.edu.cn/simple` or `https://mirrors.aliyun.com/pypi/simple/`.
- **Offline package:** verify the tarball's sha256 and install from the local path (`install.sh --file … --sha256 …`). `scripts/share_page.py` builds a static share page, with a QR code if `qrcode` is installed.
- **GitHub accelerators** are third-party. Say so, and only use them for files whose SHA-256 you verify.
- Check Python ≥3.9 + PyYAML. Node is only needed for `npx` and the Worker.
- Don't recommend random free nodes.
- Record: `state.py caps …` and `state.py set S0 verified`.

**S1 – Client** (per-OS guides, Chinese beginner tone: [clients/](references/clients/README.md)).
- Ask which device the user is setting up **now**, then open only that guide. Cover every endpoint the user cares about across sessions: iPhone/iPad, Android, Windows, macOS, Linux, OpenWrt, soft router (iStoreOS/ImmortalWrt), TV box / Android TV.
- Recommended primaries (verified 2026-10-17):
  - **iOS:** Shadowrocket (paid ~$2.99, QR + URL) — [ios.md](references/clients/ios.md). Free: Clash Mi (mihomo, best YAML fidelity), Streisand. Paid alt: Stash. Non-China Apple ID required.
  - **Android:** FlClash APK — [android.md](references/clients/android.md).
  - **Windows / macOS / Linux:** FlClash (Verge Rev OK) — [windows.md](references/clients/windows.md), [macos.md](references/clients/macos.md), [linux.md](references/clients/linux.md).
  - **OpenWrt / soft router:** OpenClash (homeproxy optional on ImmortalWrt) — [openwrt.md](references/clients/openwrt.md), [soft-router.md](references/clients/soft-router.md).
  - **TV box:** FlClash on Android TV, else gateway via router — [tv.md](references/clients/tv.md).
- **cfg-hub QR:** admin page has **no** built-in subscription QR (URL copy only). Shadowrocket can scan a QR whose payload is the full `/sub/<token>` URL; generate the QR **locally** (`deploy.py --qr` or local `qrcode`), never via a random online shortener. URL paste always works.
- **Default policy: TUN ON, System Proxy OFF, Rule mode.** The profile carries a `tun:` block (`answers.yaml → tun`), but the client's own TUN toggle wins, so always set it. No jailbreak/root.
- After import: select groups ([flclash-selection.md](references/clients/flclash-selection.md)); run the 3-step smoke test in [clients/README.md](references/clients/README.md) (trace `loc≠CN`, residential exit for Claude, ₿ 加密 not HK).
- Download from official releases. FlClash publishes `SHA256SUMS`, so verify mirror downloads against it.
- Install, admin/VPN permission and passwords are human-only steps (checklist → "tell me when done").
- Then check: the core Go version (`<core> -v`; Reality to Xray ≥ 26.9.8 needs X25519MLKEM768 → mihomo ≥1.19.9 built with go1.26+), and `doctor.py`, sections A and B2.

**S2 – Purchases via the author's links only.**
- Ask what the user already has: airport, residential IP, VPS.
- For anything missing, show the link, note and disclosure from [recommendations.yaml](references/recommendations.yaml). Open the link only after consent (`setup_wizard.py --recommend no_airport|no_residential|no_vps`, or `vps_wizard.py recommend …`):
  - no airport → 快车机场 (with static residential), mention VPN07 as the simplest option;
  - no residential exit → Webshare or LisaHost;
  - no VPS → VMISS (and LisaHost). Debian 12/13 or Ubuntu 22.04/24.04 with a public IPv4.
- This file is the **only** source of purchase links. Do not suggest other providers' affiliate links (a test enforces this).
- Payment is human-only (checklist + "tell me when done").
- Without a residential exit, keep the `ai` module off, because AI must never ride airports.

**S3 – Own VPS: keys, private config, identity, read-only check** (skip if no VPS).

```sh
python3 scripts/vps_wizard.py plan --name vps1
python3 scripts/vps_wizard.py keygen --name vps1            # dedicated ed25519 key; prints only the public key
python3 scripts/vps_wizard.py template --name vps1 --role both [--hy2]   # strict: user fills the private skeleton → intake --from-file
python3 scripts/vps_wizard.py copy-id --name vps1           # only if the provider gave a root password: hidden prompt in the user's terminal
python3 scripts/vps_wizard.py identity --name vps1          # TOFU: show the host-key fingerprint, compare with the provider console if possible
python3 scripts/vps_wizard.py check --name vps1             # READ-ONLY: OS, existing 3x-ui/xray/sing-box, busy ports, SNI probe, residential exit IP
```

- **Roles:**
  - `residential_relay`: everything leaves the VPS via the residential SOCKS5. UDP is blocked so nothing leaks around it.
  - `chatgpt`: direct fixed-IP Reality line. It can also chain the residential SOCKS5 client-side.
  - `both`: two inbounds, relay on 443 and direct on 8443.
- Over-used Reality SNIs are refused (microsoft/apple/cloudflare…). `auto` picks the fastest TLS1.3+h2 candidate from the check.
- If an existing proxy stack is found (3x-ui, xray, sing-box, hysteria), **stop and tell the user**. Deploy refuses it unless they explicitly choose `--force-existing` on a server they know is disposable.

**S4 – Approved deploy.**
1. Run `vps_wizard.py deploy --name vps1` without `--confirm`. It prints the exact change list and exits 2.
2. Show that list and ask for an explicit "yes". Ask the user to keep the provider web console open.
3. Then run `deploy --confirm`. It runs the check again and pipes `scripts/vps/setup-vps.sh` over SSH.
4. Success requires `GG_DEPLOY_OK=1` from the server's own exit-IP self-test.
5. There is no HTTP subscription port. Node parameters are then read back over SSH (`apply`).

**S5 – Profile.**
- With a VPS: `vps_wizard.py apply --name vps1 [--client-core <client's mihomo>] [--fetch-core]`. It writes `values.env` and the answers node entries, then runs build → `check_invariants` → `mihomo -t`.
- `mlkem` (X25519MLKEM768):
  - Server Xray ≥ 26.9.8 *requires* it, so it is switched on. The tool warns if the client core can't do it.
  - On older servers, it is on only when both the server and `--client-core` support it.
  - Otherwise it stays off.
- Otherwise: `setup_wizard.py`. It starts with plain-language presets (1 只有机场 / 2 机场+住宅IP / 3 机场+VPS+住宅IP 完整版 / 4 自定义), shows exits as numbered Chinese country names, prints per-provider purchase checklists when something is missing, and uses hidden input for secrets.
- Both auto-generate `CONTROLLER_SECRET`, refuse to report success on failure, and print *not exercised* when no mihomo core is available.
- Manual path:

  ```sh
  python3 scripts/build_profile.py answers.yaml --values values.env -o profile.new.yaml
  python3 scripts/check_invariants.py profile.new.yaml values.env --answers answers.yaml
  # optional, evaluates RULE-SETs against the real lists (downloads them; .mrs converted by mihomo convert-ruleset):
  python3 scripts/ruleset_snapshot.py profile.new.yaml -o /tmp/rs --shadow && \
    python3 scripts/check_invariants.py profile.new.yaml values.env --answers answers.yaml --providers /tmp/rs
  python3 scripts/validate.py profile.new.yaml values.env [<mihomo>] answers.yaml --fetch-core   # pinned test core, SHA-256 verified
  ```

**S6 – Import and node selection.** Guide: [flclash-selection.md](references/clients/flclash-selection.md).
1. Back up the live profile.
2. The user imports the new profile (Rule mode; TUN on, System Proxy off).
3. Select only the groups the wizard printed ("导入后重新选中：…"; airports-only profiles need none).
   - **Clash Verge Rev / mihomo with a controller:** run `select_nodes.py plan` (read-only), then `select_nodes.py apply` after consent. It does `PUT /proxies/<group>` and verifies with GET. Verge uses its own controller (default `127.0.0.1:9097`, secret from its settings), so pass `--controller`. The user supplies the secret locally.
   - **FlClash** has no usable controller. Use computer-use click-through or the human checklist in the guide, then "tell me when done".
4. Verify with `doctor.py --profile <profile> --client-config <FlClash config.yaml>` and the S7 exits. The override check reports key names (never values) where the client's running config differs from the profile — FlClash 0.9.0+ applies keys picked under 覆写 (DNS / NTP / sniffer / TUN / 查找进程) to every profile.

**S7 – Automated checks.**
- `python3 scripts/doctor.py --profile <p>` (cross-platform; `doctor.sh` wraps it; `--include-residential` only with consent). It covers:
  - System Proxy state, proxy env vars and the direct/TUN path;
  - tun block, ChatGPT/TikTok/Netflix exits;
  - Claude Code base-URL caveat;
  - with `--controller http://127.0.0.1:9090` (secret in `CONTROLLER_SECRET`): rule-providers with 0 rules / stale, and empty groups (all members gone → `empty-fallback: REJECT`).
- `vps_wizard.py tun-check --name vps1`: with TUN on, the plain system exit must be the residential IP.
- `python3 scripts/chatgpt_reconnect.py` checks the ChatGPT exit. Use `--fix` only with consent; it backs files up first.
- Check that DNS doesn't leak.
- Rule matching without touching the residential IP: run an isolated core with the residential and ChatGPT groups replaced by `REJECT`, and read `match … using <group>` in its log.
- **Before blaming the route for a "not available in your location" error:** read `https://policies.google.com/terms?hl=en` → `Country version`. If the account region is unsupported, no group, exit or rule can fix it (troubleshooting §24).

**S8 – Acceptance (IPPure standard + CheckCC signals).** Full guide: [acceptance.md](references/acceptance.md). Signal map: [checkcc-signals.md](references/checkcc-signals.md).
1. `python3 scripts/acceptance.py` (report-only; changes nothing, asks nothing). It checks:
   - exits of claude.ai / claude.com / api.anthropic.com against the residential IP, DNS leak, TUN;
   - *_PROXY env and the system proxy, the `ANTHROPIC_BASE_URL` relay;
   - profile routes, timezone/TZ, locale, browser languages, fonts, WebRTC;
   - the CheckCC-equivalent score + consistency.

   The report (JSON + MD, 0600) goes to `~/.config/goglobal-proxy/reports/`.
2. `python3 scripts/acceptance.py envcheck` serves the bundled local check page (all CheckCC v1.1.1 signals + our extensions) on 127.0.0.1.
   - With computer-use, open the URL yourself. Otherwise give it to the human.
   - The page posts its results back into the report, one item + remediation per hit signal.
3. External cross-checks (see `acceptance.py browser-guide`):
   - https://ippure.com/claude.html is the **final standard**: `record --page ippure`;
   - https://checkcc.org: `record --page checkcc`.
4. Fixes only with consent: show the report, then `acceptance.py --fix` asks `y` per change. Fixes cover rc proxy/TZ lines (backup kept), timezone → Asia/Singapore, and the WebRTC policy. Language order and fonts are manual.

- **Pass bar:** all network + config items green; then the score as low as achievable.
- **Residual:** document it honestly (built-in fonts, emoji, UTC+8). Never promise "no ban".
- **Local gateway:** a loopback `ANTHROPIC_BASE_URL` (local gateway) is reported, not changed.

If Reality is blocked from China, use [reality-blocked.md](references/reality-blocked.md):
- `reality_check.py` (bound to the physical interface);
- `vps_wizard.py rotate`;
- Hysteria2, CDN fallback, re-IP;
- `xui_import.py` for an existing 3x-ui panel (read-only).

Optional daily check: `healthcheck.py show-template`, then `install --time HH:MM --confirm` (opt-in; doctor + `acceptance.py --quick`).

**S9 – Optional online subscription Worker (cfg-hub).**
- See [remote-subscription.md](references/remote-subscription.md) and [worker/](worker/README.md).
- Only on a dedicated non-business domain, and only with explicit approval.
- `worker/deploy.py`:
  1. The human runs `npx wrangler login` once.
  2. `deploy.py plan --host <sub.neutral-domain>`, shown to the user.
  3. After a yes: `deploy.py run --host … --confirm [--qr]`.

  It creates KV + DO and sets the secrets (generated, never printed). It refuses business domains (private deny list), `workers.dev`, apex hosts and other existing Workers.

## Modules (plug-ins)

- `modules/<id>.yaml` = `{id, title, description, default_enabled, groups, rules: {slot: [lines]}, rule_providers, catalog?}`.
- Rule targets are `{{key}}` placeholders.
- Slots in first-match order: `hard_top, chatgpt, ai, [AI catalog block], pre_a, adblock, platform_a, cn_direct, platform_b, cn_ip, tail, ip_tail, final`.
- `direct-apps` (default on): remote-desktop / mesh-VPN / meeting apps → DIRECT by `PROCESS-NAME` + CN service domains, first in `platform_a` (after every AI/residential/LinkedIn/payment rule). If a user says an app won't connect under TUN, follow troubleshooting.md §21 (check it's a P2P app → direct-apps; in-app proxy → 不使用代理; FlClash 查找进程 on).
- See [modules/README.md](modules/README.md).

## References

- [architecture.md](references/architecture.md), [region-matrix.md](references/region-matrix.md)
- [platform-regions.md](references/platform-regions.md) + [platform-regions.yaml](references/platform-regions.yaml): exit countries each group must avoid (official sources, checked 2026-10-16). Enforced by `check_invariants.py` (FAIL for AI/ChatGPT, WARN otherwise), `select_nodes.py plan`, `doctor.py`. Prediction markets / exchanges: informational only, never routed; tell the user to follow platform terms and local law. `not_routed.hosts` must stay on the default proxy (rule 10).
- [troubleshooting.md](references/troubleshooting.md) (§24: a Google CLI saying "not eligible in your location" is the **account region**, not the route), [ai-services.yaml](references/ai-services.yaml)
- [recommendations.yaml](references/recommendations.yaml) (the only purchase links)
- [install.md](references/install.md) (S0, per-agent table), [clients/](references/clients/README.md) (multi-platform beginner guides + TUN + QR status + S6), [clients.md](references/clients.md) (FlClash/Verge paths), [claude-code-gateway.md](references/claude-code-gateway.md), [edgetunnel-worker.md](references/edgetunnel-worker.md), [remote-subscription.md](references/remote-subscription.md)
- [acceptance.md](references/acceptance.md) (S8), [checkcc-signals.md](references/checkcc-signals.md), [reality-blocked.md](references/reality-blocked.md)
- Third-party code: [THIRD_PARTY/](THIRD_PARTY/README.md) (CCBaga ccbaga-network, MIT; CheckCC v1.1.1 detection rules, MIT © yacuo/CheckCC)

## Scripts

| script | purpose | network |
|---|---|---|
| `state.py` | S0–S9 progress, choices, capabilities (non-secret; refuses secret-looking values) | none |
| `setup_wizard.py` | interview (hidden input) → answers + values (0600, secrets auto-generated) → build → check → mihomo -t; `--recommend` | opens links only after consent |
| `vps_wizard.py` | own VPS: plan/keygen/template/intake/copy-id/identity/check/deploy/apply/tun-check | SSH to the user's VPS (deploy only with `--confirm`) |
| `vps/network.py`, `vps/setup-vps.sh`, `vps/windows.py` | SSH transport, server installer, Windows ACLs (adapted from CCBaga, MIT) | SSH |
| `platform_regions.py` | classify node/pool names → exit country; `check` a profile against platform-regions.yaml; `show` the table | none |
| `private.py` | private dir, atomic 0600 writes, generated secrets | none |
| `build_profile.py` / `render_profile.py` | answers + modules (+ values) → profile / template | none |
| `assign_ai_routes.py`, `check_invariants.py`, `routing_sim.py`, `names.py` | AI rules into any profile; static invariants; helpers | none |
| `ruleset_snapshot.py` | download rule-providers → text snapshots (`--providers` for check_invariants / assign_ai_routes; `--shadow` lists dead rules) | public rule lists only |
| `validate.py` (+ `validate.sh` wrapper) | invariants (`--answers`) + Go version + `mihomo -t` in a temp dir; `--fetch-core` | providers once |
| `mihomo_core.py` | pinned mihomo test core v1.19.32: download (GitHub → accelerators), SHA-256 check, cache | GitHub / mirrors |
| `select_nodes.py` | S6 group selection via the controller API (plan / apply + verify) | localhost only |
| `share_page.py` | static share page for the offline package (+ optional QR) | none |
| `netkit.py` | stdlib HTTP/controller helpers | — |
| `node_probe.py`, `doctor.py`, `chatgpt_reconnect.py` (`.sh` = thin wrappers) | node probes, live checks, ChatGPT fix (Windows without bash) | yes |
| `acceptance.py` | S8: scripted IPPure/CheckCC checks, `envcheck` local page server, `browser-guide`, `record`; `--fix` asks per change | HTTPS traces + DNS-leak echo |
| `envcheck_engine.py`, `assets/envcheck/` | CheckCC v1.1.1 scoring (Python / browser page, MIT © yacuo/CheckCC) | page: ipinfo.io + claude.ai trace only |
| `reality_check.py` | China-side Reality/port/SNI check bound to the physical interface | TCP/TLS to the user's VPS |
| `xui_import.py` | read-only import of 3x-ui inbounds → answers + values | panel login + list / SSH read-only |
| `healthcheck.py` | opt-in daily doctor + acceptance --quick (launchd / cron / Task Scheduler) | as doctor |
| `../worker/deploy.py` | cfg-hub deploy (wrangler; human logs in) | Cloudflare |
| `secretscan.sh` | publish-time scan (referral URLs allowlisted only in recommendations.yaml) | none |

Tests: `python3 -m unittest discover -s <SKILL_DIR>/scripts/tests` (PyYAML; OpenSSH, xray, node and `MIHOMO_BIN` enable extra checks).
