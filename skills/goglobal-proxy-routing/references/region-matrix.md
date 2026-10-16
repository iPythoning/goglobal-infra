# Platform → region matrix (checked 2026-10)

| group | default | other options | pinned? | why |
|---|---|---|---|---|
| 🎵 TikTok | 🇺🇸 美国·稳定 | 🇹🇼 台湾·稳定, 🇬🇧 英国, US residential | **pinned** | Not available in HK (TikTok withdrew), CN, IN. US app runs under the TikTok USDS JV (Jan 2026). IP-region hopping hurts reach ("影响流量"); for posting/operating accounts prefer the residential option. Probe: JP一区 → BR, SG一区 → AE on one airport, so excluded. |
| 📺 YouTube (+Twitch) | 🚀 亚洲·就近 | US/JP/SG/TW/HK | no | Global, not account-sensitive. |
| 🔍 Google | 🇺🇸 美国·稳定 | 亚洲·就近 etc. | soft-pin | Same country as Gemini (on the residential group) → consistent Google account. Gemini opened to HK in Mar 2026 but stays on the AI group here. |
| 🎬 Netflix·Disney+ | 🇹🇼 台湾·稳定 | SG/JP/US/HK/UK | soft-pin | Catalog by IP; all tested regions unlocked licensed + original titles; TW fastest, full Chinese subs. |
| 🇺🇸 美区流媒体 | 🇺🇸 美国·稳定 | residential | pinned | Hulu, HBO/Max, Peacock, Paramount+, ESPN are US-only. |
| 🎧 Spotify | 🇺🇸 美国·稳定 | JP/SG/TW/HK/UK | pinned | Account country lock (prompts after ~14 days abroad). Set to the account's country. |
| 🐦 X·Twitter | 🇺🇸 美国·稳定 | JP/SG/TW, residential | pinned | Login-location risk checks. |
| 👥 Meta·FB·IG·WA | 🇺🇸 美国·稳定 | JP/SG/TW, residential | pinned | Strictest checkpointing; one country, one exit. |
| ✈️ Telegram | 🇸🇬 新加坡·稳定 | 就近/JP/US/HK | no | Asian accounts live in DC5 (Singapore). Includes geoip telegram (no-resolve). |
| 🎮 Discord | 🇯🇵 日本·稳定 | 就近/US/SG/TW | no | Blocked in Turkey (still, Oct 2026) — never use TR nodes. |
| 🐙 GitHub | 🚀 亚洲·就近 | US/JP/SG/HK | no | Region-agnostic; Copilot domains go to the AI group. |
| Ⓜ️ 微软·Bing | 🚀 亚洲·就近 | US/JP/SG/HK/DIRECT | no | Mainland CDNs already direct via geosite cn. |
| 🛒 Amazon | 🇺🇸 美国·稳定 | residential, JP | pinned | Seller accounts are IP-sensitive; residential for Seller Central. |
| 💳 支付·银行 | US residential only | — | **strict** | PayPal/Stripe/Wise/Payoneer/Airwallex/Mercury/Revolut/Brex/Venmo punish datacenter & hopping IPs; tiny traffic. |
| Claude / LinkedIn | US residential only | — | **strict** | See invariants. |
| 🤖 OpenAI | US VPS fixed IPv4 | airport fallback (no HK) | pinned | ChatGPT unsupported in HK/CN. |

Stable vs fastest: account-sensitive platforms use a **same-exit** `·稳定` group (fastest entry, constant IP). Region-agnostic traffic may use `🚀 亚洲·就近` (fastest of HK/JP/SG/TW, IP may change).

## Re-test after changing airports
```sh
python3 scripts/node_probe.py --mihomo <go1.26 mihomo> --interface en0 \
  --provider <airport-a provider file> --provider <airport-b provider file> \
  --platform '<US node>' '<TW node>' '<SG node>' '<JP node>' '<HK node>'
```
Reading results: TikTok `HK-blocked` / wrong country → exclude; Netflix `301 …/xx/title` = region xx unlocked, `200` = US, `404` = not unlocked; `same_exit_groups` → `·稳定` filters.
Example single-run numbers from one mainland home line (night): US 64 Mbps, HK 62, TW 52, SG 29, JP 28; latency JP/TW ~50–90 ms, US ~170 ms. Your numbers will differ.
