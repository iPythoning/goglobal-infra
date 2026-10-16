# Architecture / 架构

```
              ┌── 🇺🇸 Claude ─────────┐  (Claude, Anthropic, other foreign AI, IP-check sites, foreign DNS)
              │                       ├─ 🇺🇸 US-住宅·直连 ─┬─ 🇺🇸 HK中转·美国出口  (HK VPS, server-side chain → residential SOCKS5)
 rules ──────►├── LinkedIn ───────────┘                    └─ 🇺🇸 US-住宅·VPS链   (residential SOCKS5 via dialer-proxy US VPS)
              ├── 💳 支付·银行 ─────── 🇺🇸 US-住宅·直连           → all exit at ONE residential IP
              ├── 🤖 OpenAI ─────────── 🇺🇸 US-VPS·Reality (fixed IPv4) │ backup: airport fallback, no HK
              ├── platform groups ──── ·稳定 / 亚洲·就近 / region url-test (airport providers, filter by name)
              ├── CN / CN AI ───────── DIRECT
              └── MATCH ────────────── 节点列表
```

## Node layers
- **Self-built (static, hand-written):** HK relay VPS (3x-ui/Xray VLESS-Reality, outbound chained to the residential SOCKS5), US VPS (VLESS-Reality), residential SOCKS5 with `dialer-proxy` to the US VPS. Reality with Xray ≥ 26.9.8 needs `support-x25519mlkem768: true` and a **go1.26-built mihomo** on the client.
- **Airports via `proxy-providers`:** groups never hard-code airport node names; they use `use:` + `filter`/`exclude-filter`, so airport renames never touch groups/rules. 家宽/住宅 (3–5x billing) nodes are excluded from automatic groups.

## "·稳定" groups (stable exit, fastest entry)
Airports often expose one landing server through several entries (直连/AWSJP/AS…). Probing showed all entries of one zone share **the same exit IP**. A `url-test` restricted to one zone (`filter: 美国一区`, tolerance 100) therefore picks the fastest entry while platforms always see the same IP/country — no "new location" risk checks. Mixing zones (一区 + 二区) would change the exit IP. Verify with `scripts/node_probe.py` before trusting a filter.

## Rule order (first match wins)
1. LinkedIn → `🇺🇸 US-住宅·直连`
2. QUIC reject (UDP 443) for chatgpt/openai/oai*/claude/anthropic
3. `RULE-SET,openai` → 🤖 OpenAI; `RULE-SET,claude` → 🇺🇸 Claude
4. Feishu/Lark & other domestic work tools DIRECT; IP-check sites → 🇺🇸 Claude (so checkers show the residential IP)
5. private → DIRECT; **CN AI (`category-ai-cn`) → DIRECT before foreign AI**
6. Foreign AI lists (`AI.list`, `category-ai-!cn`, explicit domains) → 🇺🇸 Claude
7. **Platform group A — before CN-direct:** TikTok, Meta (FB/IG/WA/Threads), X, Telegram, Discord, Hulu/HBO (before Disney: geosite `disney` contains hulu), Netflix/Disney+, Spotify, payments. These have no mainland business, so they must never fall into DIRECT.
8. douyin DIRECT; `RULE-SET,routing-cn-domain` → DIRECT
9. **Platform group B — after CN-direct:** YouTube/Twitch, Google, GitHub, Bing/Microsoft, Prime Video/Amazon. They have mainland CDNs that should stay direct.
10. `routing-cn-ip` (no-resolve) DIRECT … Telegram/Netflix IP sets (no-resolve) … `GEOIP,CN,DIRECT` … `MATCH,节点列表`.

## Rule providers
MetaCubeX `meta-rules-dat` (`geo/geosite/<name>.mrs`, `geo/geoip/<name>.mrs`, behavior domain/ipcidr, format mrs, interval 86400) plus blackmatrix7 Claude/OpenAI (classical yaml) and ACL4SSR AI.list. If downloads fail on first load, the explicit DOMAIN-SUFFIX lines still route the main sites.

## DNS (leak-free)
```yaml
dns:
  enhanced-mode: fake-ip
  ipv6: false
  nameserver: [https://1.1.1.1/dns-query#🇺🇸 Claude, https://8.8.8.8/dns-query#🇺🇸 Claude]
  default-nameserver: [223.5.5.5, 119.29.29.29]          # bootstraps DoH hostnames only
  proxy-server-nameserver: [https://223.5.5.5/dns-query]  # resolves proxy server names, must be direct
  direct-nameserver: [https://223.5.5.5/dns-query]        # for DIRECT traffic (nearby CDN)
  nameserver-policy: {"geosite:cn,private": [https://223.5.5.5/dns-query]}
  respect-rules: true
  # no fallback / fallback-filter
```
A foreign name is never sent to a domestic resolver; domestic names get domestic CDN answers.
