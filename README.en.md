# GoGlobal Infra

[Site](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **Official entry:** the playbook and one-click agent prompt → https://ipythoning.github.io/goglobal-infra/#agent-prompt · pinned package with SHA-256 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz

Practical network infrastructure for people in **censored or heavily filtered regions** who need overseas LLMs and social platforms. Reviewable mihomo / Clash routing, fixed egress where it matters, and separate acceptance for DNS, WebRTC, timezone and related signals. **No promise of zero bans, anonymity, or zero disruption.**

Primary Skill: [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md) (sibling of [flclash-ai-privacy](skills/flclash-ai-privacy/SKILL.md)).

---

## Pain

In mainland China, Iran, Russia, Vietnam, Myanmar, parts of the Middle East and Central Asia, and similar environments, the hard part is rarely “the site loads.” It is environment consistency:

| Pain | What you see | Why it hurts |
| --- | --- | --- |
| Datacenter / shared VPN egress | CAPTCHA, soft blocks, endless re-auth on Claude / ChatGPT | Platforms treat cheap shared and cloud IPs as high risk |
| DNS leak | Proxy on, resolution still via local ISP | US egress + domestic resolvers = contradictory signals |
| WebRTC / IPv6 bypass | Browser exposes real IP or another proxy | Page IP ≠ app/API IP |
| One node for everything | AI, payments, TikTok, Netflix share one dirty path | Region mismatches and risk stack together |
| ChatGPT “reconnecting” | QUIC / drifting nodes / no sticky IPv4 | Sessions die; hard to debug |
| Reality blocked | Handshake fails from the local network | Swapping airports without a runbook wastes time |
| Fingerprint clash | UTC+8, local language, fonts, relay `BASE_URL` | Tools like IPPure / CheckCC score “local-user” risk |
| Fake “residential” labels | Name says home broadband; ASN says datacenter | Short probes pass; account risk remains |

Public notes: Anthropic documents **unsupported regions** and may act on accounts created from them; community checkers ([IPPure Claude](https://ippure.com/claude.html), [CheckCC](https://checkcc.org)) split egress, DNS, WebRTC, locale and fonts into measurable signals. This repo teaches you to **measure and fix layers separately**. It does not claim to bypass provider ToS or regional policy.

---

## Features

- **Service routing, not one tunnel**: Claude / LinkedIn / payments → one US static residential exit; ChatGPT → fixed US VPS; social, streaming, chat and developer traffic by region.
- **Invariant checks**: no airport members in the residential group; shared subs out of ChatGPT backup; DNS without fallback; Stripe/PayPal before OpenAI rulesets.
- **Wizard + private home**: secrets via hidden input; all private files under `~/.config/goglobal-proxy/`.
- **S8 acceptance**: `acceptance.py` aligned with IPPure; local CheckCC v1.1.1–parity page in `assets/envcheck/`.
- **Reality-blocked runbook**: NIC-bound probe, rotate port/SNI/Hysteria2, CDN, re-IP, read-only 3x-ui import.
- **Optional cfg-hub**: Worker subscription + deploy helper (secrets never printed).
- **Multi-client notes**: macOS / Windows / Android / iOS; TUN on, system proxy off by default.

---

## Advantages

| Common approach | This Skill |
| --- | --- |
| Global VPN / single node | Per-platform groups; no silent failover to unverified exits |
| “IP country only” | Also checks DNS, WebRTC, TUN, timezone, language, fonts |
| Hand-edit YAML forever | Agent-readable S0–S9 flow; review before apply |
| Guess-and-swap nodes | Layered evidence: invariants, doctor, validate, acceptance |
| Chase detector scores | Does **not** rewrite fonts to game scores; network ≠ device layer |

---

## Cases

### 1) IPPure · Claude environment check

Live page: [https://ippure.com/claude.html](https://ippure.com/claude.html)

Redacted screenshot from an acceptance run under this Skill (egress IPs blurred; local font signals may still add points—expected):

![IPPure Claude check: US egress, no WebRTC real-IP leak, no domestic DNS, low overall risk](docs/assets/cases/ippure-claude-acceptance.jpg)

Signals visible in the shot:

- `claude.ai` egress in the United States (Ashburn area)
- WebRTC: **no real IP leak**
- DNS: overseas resolvers only — **no domestic ISP DNS**
- About **22 / 100 · low risk**; remaining weight often from **installed CJK fonts** (device layer, separate from routing)

### 2) CheckCC · environment fingerprint

Live page: [https://checkcc.org](https://checkcc.org)

CheckCC scores dozens of signals (timezone, language, fonts, egress, WebRTC, DNS, reachability). This Skill ports the same class of checks into `acceptance.py envcheck` (MIT; see `THIRD_PARTY/`) and keeps checkcc.org / ippure.com as **external cross-checks** (both routed via the US residential group).

> A case shows one measured network environment. It does **not** prove long-term stability, residential purity, or account safety.

---

## Benefits

- Fewer “page works, account keeps tripping risk” loops: egress, DNS and WebRTC verified apart.
- ChatGPT, Claude, social and payments stop sharing one dirty path.
- When Reality is blocked, you get a runbook instead of endless node roulette.
- An agent can walk a novice from client install to S8; unrelated routing and subscriptions stay intact.

---

## Value

Turns “export networking” from folklore into **repeatable engineering**: reviewable rules, local secrets, public reference checkers, documented limits. Useful for trade, content and engineering teams that need overseas LLMs and social apps under censorship—while staying honest that **policy and device fingerprints can still block you**.

---

## How to apply

### 1. Install the Skill

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

Swap `--agent` for Codex / Cursor / OpenCode / Copilot. Bootstrap and offline notes: [install.md](skills/goglobal-proxy-routing/references/install.md).

Tell the agent: **“Use goglobal-proxy-routing to configure from scratch”** (S0–S9).

### 2. Wizard only

```sh
python3 -m pip install pyyaml
cd skills/goglobal-proxy-routing
python3 scripts/setup_wizard.py
python3 scripts/validate.py ~/.config/goglobal-proxy/profile.<timestamp>.yaml \
  ~/.config/goglobal-proxy/values.env --fetch-core
python3 scripts/acceptance.py
```

Cross-check in a browser: ippure.com/claude.html and checkcc.org.

### 3. Start here

| Goal | Link |
| --- | --- |
| Main Skill | [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md) |
| Legacy helper | [flclash-ai-privacy](skills/flclash-ai-privacy/SKILL.md) |
| Beginner guides | [中文](docs/tutorial.zh-CN.md) · [English](docs/tutorial.en.md) |
| Historical case | [Advanced](docs/advanced-routing.en.md) |

One documented live client in this repo: macOS / FlClash **0.8.98**. Other clients need their own acceptance.

---

## Routing map

Nine visible groups by default (`answers.yaml` can rename / retarget; regional pools stay `hidden`):

```mermaid
flowchart TB
  subgraph clients[Clients]
    B[Browser / AI CLI / App]
  end
  B --> T[System proxy or TUN]
  T --> R{Ordered service rules}
  R --> RES[US residential<br/>Claude · LinkedIn · pay · checkers]
  R --> GPT[ChatGPT<br/>fixed US VPS]
  R --> GOOG[Google]
  R --> SOC[Social / commerce]
  R --> MEDIA[Streaming]
  R --> TEL[Messaging]
  R --> DEV[Developers]
  R --> DEF[Default proxy]
  R --> MAN[Manual]
  RES --> IP[(Same static residential IP)]
  GPT --> VPS[(Sticky VPS IPv4)]
```

Mainland AI / `geosite:cn` stay DIRECT where configured. Foreign DoH via residential; domestic DoH for CN names; **no DNS fallback**.

---

## Limits

Low detector score ≠ account safety. Node marketing labels ≠ residential ASN. Public files are placeholders only. Checkers and this repo share no official partnership.

## Sources

[FlClash](https://github.com/chen08209/FlClash) · [Mihomo](https://wiki.metacubex.one/en/config/) · [IPPure](https://ippure.com/claude.html) · [CheckCC](https://checkcc.org)

Repo: [iPythoning/goglobal-infra](https://github.com/iPythoning/goglobal-infra) · Related: [shop.paibao.ai](https://shop.paibao.ai)

```sh
python3 -m pip install -r requirements.txt
python3 scripts/build_site.py --config site.json
```
