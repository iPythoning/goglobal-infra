---
name: goglobal-proxy-routing
description: Interview the user, then build, verify and install a mihomo (FlClash / Clash Verge Rev) profile with plug-in modules - AI/LinkedIn/payments pinned to one US static-residential IP, ChatGPT on a fixed US VPS, account-safe social/e-commerce exits (TikTok never HK), streaming/telecom/dev groups, hidden region pools, leak-free DNS - plus a ChatGPT reconnect fix, troubleshooting checklist and referral recommendations when the user lacks an airport/VPS/residential IP. Placeholders only; no account-safety guarantee.
---

# GoGlobal proxy routing (interactive, plug-in modules)

Use with any agent that can run shell commands on the user's machine. The agent **interviews the user step by step**, writes a non-secret `answers.yaml` + a private `values.env`, builds the profile from `modules/`, checks it statically and with the real core, and helps the user load it. If you cannot run commands, produce the plan and commands instead of claiming success.

Layout (default answers): 9 visible groups — `🚀 默认代理`, `🏠 美国住宅`, `🤖 ChatGPT`, `🔍 Google`, `🌐 社媒电商`, `📺 国外媒体`, `✈️ 通讯`, `🛠️ 开发者`, `🔧 手动选节点` — plus hidden pools (`hidden: true`, FlClash honours it in rule mode). **All group names are configurable** in `answers.yaml → group_names`; every script reads them from there (`--answers`), nothing is hard-coded.

## Hard invariants (never relax without the user's explicit decision)

1. **The residential group** (`group_names.residential`) contains only lines that exit at the single US static-residential IP (client chain to the residential SOCKS5/HTTP, or a server-side relay node `role: residential_relay`). No airport, auto, or DIRECT. It carries Claude/Anthropic, **every AI/LLM service and its dependent domains** (Gemini + Google sign-in/static/API, Copilot, Cursor, Perplexity, Grok…), LinkedIn, payments/banking and IP-check sites.
2. **ChatGPT/OpenAI** uses a self-hosted VPS (fixed IPv4); the airport backup is hidden and excludes Hong Kong. Stripe/PayPal rules come **before** `RULE-SET,openai` (that list contains stripe.com). QUIC/UDP 443 to OpenAI/Claude/Google-auth is rejected.
3. **LinkedIn** → residential (otherwise it may redirect to linkedin.cn).
4. **DNS:** foreign names via DoH routed through the residential group (`#<residential>`); domestic DoH only for `geosite:cn,private`; `respect-rules: true`; no `fallback`; `ipv6: false`.
5. **TikTok never exits in HK**, nor via exits TikTok misdetects (`constraints.tiktok_forbidden_filters`, e.g. JP一区→Brazil, SG一区→UAE). The social group's options are checked for this.
6. No AI host may first-match a url-test/fallback/load-balance/airport-provider/DIRECT path. Catalog: `references/ai-services.yaml`.
7. Never stop/restart the user's client or close connections without permission. FlClash cannot be reloaded externally: the user reapplies the profile.
8. Never ask for secrets in chat. Secrets are typed by the user into `setup_wizard.py` (hidden input) or edited locally into `values.env` (mode 600).

## Workflow (interview → build → verify → install)

1. **Discover (read-only).** OS, client, embedded core **and Go version** (`<core> -v`; Reality with X25519MLKEM768 needs go1.26+), active profile path, TUN/system proxy. FlClash macOS: profiles `~/Library/Application Support/com.follow.clash/profiles/<id>.yaml`, current id = `currentProfileId` in `~/Library/Preferences/com.follow.clash.plist`. See [clients.md](references/clients.md).
2. **Interview, one topic at a time** (or let the user run `python3 scripts/setup_wizard.py`, which asks the same with hidden input for secrets):
   1. **Airports:** how many Clash/mihomo subscriptions, names (URLs are secret).
   2. **Own VPS / relay nodes:** protocol (`vless-reality`, `vmess-ws`, `trojan`, `hysteria2`, `shadowsocks`, `socks5`, `http`), role (`chatgpt` dedicated + residential front, `residential_relay` = server already forwards to the residential IP, `general`).
   3. **Residential / static IP exit:** SOCKS5/HTTP account, which own node fronts it (`dialer-proxy`), the exit IP for verification.
   4. **Target exits per category** (first = default): `proxy`, `google`, `social`, `media`, `telecom`, `dev`; `aliases` (Spotify account country, US-only streaming); stable-pool filters (measure with `node_probe.py`).
   5. **Modules** on/off: `ai` (residential AI), `chatgpt`, `social`, `streaming`, `telecom`, `dev`, `adblock` (off by default).
3. **Recommendations step (only when something is missing).** Show the link + note and the disclosure line from [recommendations.yaml](references/recommendations.yaml) (the author's referral links), ask, then open with `open` (macOS) / `xdg-open` (Linux) / `start` (Windows) — or `setup_wizard.py --recommend <need>`:
   - no airport → 快车机场（带静态住宅）, mention VPN07 as the simplest option;
   - no residential exit → Webshare and LisaHost;
   - no VPS / relay → VMISS (and LisaHost).
   Placeholder entries (`TODO…`/example) are skipped. Without a residential exit, keep the `ai` module off (AI must never ride airports).
4. **Build + check.**
   ```sh
   python3 scripts/build_profile.py answers.yaml --values values.env -o profile.new.yaml
   python3 scripts/check_invariants.py profile.new.yaml values.env --answers answers.yaml
   bash scripts/validate.sh profile.new.yaml values.env <go1.26 mihomo>
   ```
   Existing profile instead of a fresh build: `assign_ai_routes.py <profile> --answers answers.yaml --ai-members '<line1>,<line2>' -o new.yaml` adds the catalog block idempotently.
5. **Install reversibly.** `cp -p live.yaml live.yaml.bak-<tag>-$(date +%Y%m%d-%H%M%S)`, write in place, ask the user to reapply the profile in the client and re-pick the residential/ChatGPT selections (selections are stored per group name).
6. **Verify after reapply.** `scripts/doctor.sh` (`RES_GROUP=<name>`; `--include-residential` only with consent). Rule matching without touching the residential IP: run an isolated core with the residential and ChatGPT groups replaced by `REJECT` and read `match … using <group>` in its log. ChatGPT: `scripts/chatgpt_reconnect.sh`.
7. **Report honestly.** Config valid / live route verified / region detection / account status (unknown). Never promise no bans.

## Modules (plug-ins)

`modules/<id>.yaml` = `{id, title, description, default_enabled, groups, rules: {slot: [lines]}, rule_providers, catalog?}`. Rule targets are `{{key}}` placeholders (`group_names` keys, `aliases`, `dns_group`). Slots (first-match order): `hard_top, chatgpt, ai, [AI catalog block], pre_a, adblock, platform_a, cn_direct, platform_b, cn_ip, tail, ip_tail, final`. Add a module: drop a new yaml in `modules/`, add its group key to `group_names`/`categories`, enable it in `answers.modules`. See [modules/README.md](modules/README.md).

## References

- [architecture.md](references/architecture.md) – groups, rule order, DNS. [region-matrix.md](references/region-matrix.md) – per-platform exits.
- [troubleshooting.md](references/troubleshooting.md) – checklist (#17 "AI site A opens, B does not").
- [ai-services.yaml](references/ai-services.yaml) – AI catalog. [recommendations.yaml](references/recommendations.yaml) – referral links (schema inside).
- [clients.md](references/clients.md), [claude-code-gateway.md](references/claude-code-gateway.md), [edgetunnel-worker.md](references/edgetunnel-worker.md), [remote-subscription.md](references/remote-subscription.md) (online-editable remote subscription Worker in [worker/](worker/README.md)).

## Scripts

| script | purpose | network |
|---|---|---|
| `setup_wizard.py` | interview (hidden secret input) → answers.yaml + values.env (600) → build + check; `--recommend` | opens links only after consent |
| `build_profile.py` | answers + modules (+ values) → profile / template | none |
| `render_profile.py` | template + values → profile | none |
| `assign_ai_routes.py` | catalog → AI rules in any profile (group names from answers) | none |
| `check_invariants.py` | static invariants (names from `--answers`) | none |
| `routing_sim.py`, `names.py` | helpers | none |
| `validate.sh` | Go version + invariants + `mihomo -t` in a temp dir | providers once |
| `node_probe.py` | per-node latency / exit / platform region | airport nodes only |
| `doctor.sh`, `chatgpt_reconnect.sh` | live checks / ChatGPT fix | yes |
| `secretscan.sh` | publish-time scan (referral URLs allowlisted only in recommendations.yaml) | none |

Tests: `python3 -m unittest discover -s <SKILL_DIR>/scripts/tests` (PyYAML).
