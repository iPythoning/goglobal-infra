---
name: goglobal-proxy-routing
description: Install and verify a mihomo (FlClash / Clash Verge Rev) profile with AI split routing (Claude/LinkedIn/payments pinned to one US static-residential IP, ChatGPT on a fixed US VPS), region-aware platform groups (TikTok never HK, same-exit "·稳定" groups, Netflix/Telegram/Meta/X by region), DNS-leak-free DNS, a one-click ChatGPT reconnect fix and an item-by-item troubleshooting checklist. Placeholders only; no account-safety guarantee.
---

# GoGlobal proxy routing (AI + region-aware platforms)

Use this Skill with any agent that can run shell commands on the user's machine. It builds a **complete mihomo profile** from a template and a private `values.env`, checks it statically and with the real core, and helps the user load it. If the agent cannot run commands, produce the plan and commands instead of claiming success.

Read first: [references/architecture.md](references/architecture.md) (what goes where and why), then the reference for the task.

## Hard invariants (never relax without the user's explicit decision)

1. **Claude/Anthropic, LinkedIn and payments exit only at the single US static-residential IP.** Every selectable option in `🇺🇸 Claude`, `🇺🇸 US-住宅·直连` (LinkedIn target) and `💳 支付·银行` must resolve to that IP: a client-side chain ending in the residential SOCKS5, or a server-side relay listed in `RESIDENTIAL_RELAY_NODES`. No airport groups, no DIRECT, no second "residential" proxy with a different exit. `scripts/check_invariants.py` enforces this.
2. **ChatGPT/OpenAI** uses a self-hosted US VPS (fixed IPv4); the airport backup excludes Hong Kong. QUIC/UDP 443 to OpenAI and Claude is rejected (forces TCP, stops reconnect loops).
3. **LinkedIn** is forced to the US residential group (otherwise it can redirect to linkedin.cn, which is unusable).
4. **DNS:** foreign names → DoH sent through the US group (`https://1.1.1.1/dns-query#🇺🇸 Claude`); domestic DoH only via `nameserver-policy` for `geosite:cn,private`; `respect-rules: true`; **no `fallback`**; `ipv6: false`.
5. **TikTok never exits in HK** (TikTok left HK; also not CN/IN). Re-probe nodes: one airport's JP一区 was seen by TikTok as Brazil and SG一区 as UAE.
6. Never stop/restart the user's running client or close their connections without permission. FlClash cannot be reloaded externally: the user re-selects the profile (or reopens the app).

## Workflow

1. **Discover (read-only).** OS, client (FlClash / Clash Verge Rev / mihomo CLI), embedded core version **and Go version** (`<core> -v`), active profile path, TUN/system proxy, existing self-built nodes and airport subscriptions. Never print secrets, subscription URLs or credentials.
   - FlClash (macOS): profiles in `~/Library/Application Support/com.follow.clash/profiles/<id>.yaml`; the *current* id is `currentProfileId` in `~/Library/Preferences/com.follow.clash.plist` (an imported copy gets a new id — check before editing).
   - Clash Verge Rev: see [references/clients.md](references/clients.md); its bundled core may be a go1.22 build that cannot do X25519MLKEM768 Reality.
2. **Fill values.** Copy `templates/values.example.env` → private `values.env` (mode 600, outside any repo). The user supplies the values locally; do not ask for secrets in chat.
3. **Probe nodes (optional, recommended).** `scripts/node_probe.py` with an isolated core and `--interface <physical NIC>` measures latency and exit IP per node; nodes with the same exit IP across entries become one `·稳定` filter. Add `--platform` nodes for TikTok/Netflix/Gemini region checks. See [references/region-matrix.md](references/region-matrix.md).
4. **Render + validate.**
   ```sh
   python3 scripts/render_profile.py templates/profile.template.yaml values.env -o profile.new.yaml
   bash scripts/validate.sh profile.new.yaml values.env <path-to-go1.26-mihomo>
   ```
5. **Install reversibly.** Back up the live profile (`cp -p live.yaml live.yaml.bak-<tag>-$(date +%Y%m%d-%H%M%S)`), write the new file in place, keep the selection names stable, then ask the user to reapply the profile in the client UI.
6. **Verify after reapply.** `scripts/doctor.sh` (add `--include-residential` only with the user's consent: it sends one request through the residential path). ChatGPT issues: `scripts/chatgpt_reconnect.sh` (diagnose) → `--fix` / `--restart-app`.
7. **Report honestly.** Separate: config valid, live route verified, region detection, account status (unknown). Never promise no bans.

## References

- [architecture.md](references/architecture.md) – groups, rule order (before/after CN-direct), rule-providers, DNS.
- [region-matrix.md](references/region-matrix.md) – per-platform region table, which platforms are pinned and why, how to re-test.
- [troubleshooting.md](references/troubleshooting.md) – checklist with verification commands.
- [clients.md](references/clients.md) – FlClash vs Clash Verge Rev (go1.26 core for app *and* service), profile import.
- [claude-code-gateway.md](references/claude-code-gateway.md) – `ANTHROPIC_BASE_URL` local gateway ECONNREFUSED.
- [edgetunnel-worker.md](references/edgetunnel-worker.md) – optional Cloudflare Worker line with SOCKS5 to the residential exit (ToS warning).
- [remote-subscription.md](references/remote-subscription.md) – planned Worker-hosted master profile with client auto-update.

## Scripts

| script | purpose | network |
|---|---|---|
| `render_profile.py` | template + values → profile (600, refuses to overwrite, fails on missing values) | none |
| `check_invariants.py` | static checks of the invariants above | none |
| `validate.sh` | core Go version + invariants + `mihomo -t` in a temp dir | rule/proxy providers once |
| `node_probe.py` | per-node latency / exit / platform region via isolated core | airport nodes only |
| `doctor.sh` | item-by-item live checks via the client's mixed port | yes (residential opt-in) |
| `chatgpt_reconnect.sh` | ChatGPT exit, QUIC rule, dead local bridge in `~/.codex/config.toml`, DNS flush, close OpenAI conns | yes |
| `secretscan.sh` | scan the Skill before publishing | none |

Tests: `python3 -m unittest discover -s <SKILL_DIR>/scripts/tests` (needs PyYAML).
