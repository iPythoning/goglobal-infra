# Region matrix (default answers; every group name and exit is configurable in answers.yaml)

| traffic | group / target | default exit | options | pinned? | why |
|---|---|---|---|---|---|
| Claude, Gemini (+Google auth/static), all other AI, IP-check | 🏠 美国住宅 | US static residential | only lines exiting at the same residential IP | **strict** | Ban risk; Gemini breaks with mixed exits. |
| LinkedIn | 🏠 美国住宅 | residential | — | **strict** | Otherwise redirects to linkedin.cn. |
| Payments / banking (PayPal, Stripe, Wise, Payoneer, Airwallex, Mercury, Revolut, Brex, Venmo) | 🏠 美国住宅 | residential | — | **strict** | Risk engines hate datacenter IPs and IP hopping. Stripe before the OpenAI list. |
| ChatGPT / OpenAI | 🤖 ChatGPT | own US VPS, fixed IPv4 | hidden airport fallback without HK | pinned | Not supported in HK/CN; reconnect loops on hopping exits. |
| Google suite (not YouTube) | 🔍 Google | residential | 🇺🇸 美国·稳定 | pinned | Same Google identity as Gemini (costs residential traffic for Drive/Photos). |
| X, Meta (FB/IG/WhatsApp/Threads), TikTok/CapCut, Amazon (+Seller Central) | 🌐 社媒电商 | 🇺🇸 美国·稳定 | residential, 🇹🇼 台湾·稳定, 🇬🇧 英国 | **pinned** | Account-sensitive → one country, one exit. TikTok unavailable in HK/CN/IN; JP一区 was seen as Brazil and SG一区 as UAE, so they are not options. |
| YouTube, Twitch, Netflix, Disney+ | 📺 国外媒体 | 🇹🇼 台湾·稳定 | SG/JP/US stable, HK, UK | no | Full catalogue + Chinese subtitles in TW; fast. |
| Hulu, HBO Max, Peacock, Paramount+, ESPN | alias `us_media` → 🇺🇸 美国·稳定 | US | — | pinned | US-only services. |
| Spotify | alias `spotify` → pool of the account country | US | — | pinned | Account country lock (~14 days abroad). |
| Telegram, Discord, Line | ✈️ 通讯 | 🇸🇬 新加坡·稳定 | ♻️ 自动·亚洲, JP, US | no | Asian Telegram accounts live in DC5 (SG). No Turkey (Discord blocked). |
| GitHub, Docker, npm, PyPI, Homebrew, Vercel | 🛠️ 开发者 | ♻️ 自动·亚洲 | US, HK | no | Region-agnostic; Copilot/Cursor/Claude Code are AI → residential. |
| Microsoft/Bing, Steam, news, everything else foreign | 🚀 默认代理 | ♻️ 自动·亚洲 | pools, 🔧 手动选节点, DIRECT | no | MATCH / 漏网之鱼. Microsoft login is in the AI catalog (residential). |
| Mainland sites, Apple/Microsoft CN CDNs, Douyin, Alibaba(.com) | DIRECT | — | — | — | geosite cn / geoip CN. |

Stable vs fastest: account-sensitive traffic uses a **same-exit** `·稳定` pool (fastest entry, constant exit IP); region-agnostic traffic uses `♻️ 自动·亚洲`. The `·全部` pools (🇺🇸/🇯🇵/🇸🇬) take every node of a region with wide name matching (中文 / flag emoji / English / `SG01` codes; codes must not touch other letters, so `AWSJP` is not JP); they are offered under 🚀 默认代理 only, never for account-sensitive groups. Subscriptions whose node names carry no region get `airports[].region`. Re-test exits and platform detection after an airport change with `scripts/node_probe.py --platform`, then update `pools[].filter` and `constraints.tiktok_forbidden_filters`.

Platform exit-region limits (which exit countries each group must avoid, verified against official pages 2026-10-16) live in `references/platform-regions.md` / `platform-regions.yaml`; `check_invariants.py` enforces them (FAIL for AI/ChatGPT, WARN otherwise) and `select_nodes.py plan` / `doctor.py` check live exits. Prediction markets and exchanges are listed there for information only, with no routing.
