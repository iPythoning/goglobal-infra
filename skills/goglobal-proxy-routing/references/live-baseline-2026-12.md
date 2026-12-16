# 实测基线 · 2026-12（FlClash / mihomo）

> 2026-12-02 首次记录；2026-12-16 按当前激活 profile 与运行时 `config.yaml` 重新脱敏核对。
> 本次只做配置结构的只读核对与文档更新，未改动本机 FlClash 配置，也未重新联网验证；可用性结论沿用 2026-12-02/03 的记录。

这份文件记录一套**正在使用、可联网验证**的分流配置结构，用于校准 Skill 生成的默认模型与文档。
它只记录**结构与策略**：订阅链接、UUID、住宅账号、真实 IP 全部省略，不随仓库分发。

- 客户端：FlClash 0.9.6（mihomo 内核），mixed-port `7890`，`mode: rule`；profile 写有 `find-process-mode: always`、`unified-delay: true`；运行时经 FlClash 全局覆写再启用 `tcp-concurrent: true`、`ipv6: false`
- 网络接管：运行时 TUN 开启（device `FlClash`，stack `mixed`，mtu `1500`，`auto-route` / `auto-detect-interface`，`dns-hijack: any:53`，`route-exclude-address: 100.64.0.0/10`）；`sniffer` 开启（HTTP / TLS / QUIC，`override-destination: true`）
- DNS：`127.0.0.1:5353`（fake-ip，`respect-rules: true`）
- 节点来源：5 个 `proxy-providers`（机场订阅）+ 5 个自定义节点（2 条 VLESS-Reality + 3 条住宅 SOCKS5）
- 规则：773 条；顶层 `RULE-SET` 36 处（连同 QUIC 条件里的 `RULE-SET` 共 40 处），引用 32 个 rule-provider（31 个来自 MetaCubeX `meta-rules-dat` 的 `.mrs`，1 个 ACL4SSR `AI.list`，classical / text）；32 个 provider 全部被引用

## 1. 节点层

| 类别 | 入口 | 出口特征 | 用途 |
|---|---|---|---|
| 住宅直连 | 住宅 SOCKS5，无 `dialer-proxy`（`US-住宅·Webshare`） | 住宅 IP | AI 账号 / 支付验证候选 |
| 住宅链式（自建前置） | 住宅 SOCKS5，`dialer-proxy` 经自建 Reality（`US-住宅·Pulse链` ← `Pulse-LA·Reality`） | 住宅 IP（入口经自建中转） | 住宅不可直连时的替代 |
| 住宅链式（机场前置） | 住宅 SOCKS5，`dialer-proxy: ♻️ 自动·亚洲`（`US-住宅·专线链`，2026-12-03 新增） | 住宅 IP（入口走机场自动池） | 新增住宅候选；排列在 `静态住宅` 与三组 AI 的选项首位，实际出口未在本次核对中重新验证 |
| 自建中转 | VLESS-Reality（TCP + TLS，`xtls-rprx-vision`）：`HK中转·美国出口`、`Pulse-LA·Reality` | 美国机房 IP | 机场全挂兜底、链式前置；`Pulse-LA·Reality` 直连出口曾实测 Stripe 可用 |
| 机场节点 | 5 家订阅；`·稳定` 池按同一落地机房过滤（`美国一区` 等） | 机场 IP，按地区 | 一般浏览 / 流媒体 / 非账号敏感业务 |

**结论：住宅路径是"候选"，不是"保证"。** 节点名带「住宅」不等于真住宅；只有实测出口 IP 与住宅账号一致时才算。两个名字不同的「住宅」节点还可能共用同一 `server:port`——换之前先比对结构，再谈「换落地」。

## 2. 分组（24 个：13 个 select + 11 个隐藏 url-test 池）

13 个 select 组里，界面可见 7 个、标记 `hidden` 6 个。下表列的是 `proxy-groups` 中的选项顺序（首项在前），**不是本机当前选中项**。

| 组 | 类型 | 选项顺序（首项 → 备选） |
|---|---|---|
| 🚀 默认代理 | select（可见） | ♻️ 自动·亚洲 → 🇺🇸 美国·稳定 → 🇺🇸 美国·全部 → 🇯🇵 日本·稳定 → 🇯🇵 日本·全部 → 🇸🇬 新加坡·稳定 → 🇸🇬 新加坡·全部 → 🇹🇼 台湾·稳定 → 🇭🇰 香港 → 🇬🇧 英国 → 📋 全部节点（未验证候选）；另 `use` 5 家 provider |
| 🏠 静态住宅 | select（可见） | 🇺🇸 US-住宅·专线链 → 🇺🇸 US-住宅·Pulse链 → 🇺🇸 US-住宅·Webshare → 🇺🇸 HK中转·美国出口 |
| 🤖 Claude | select（可见） | 同「静态住宅」4 项 → 5 家机场节点（`use`，未验证候选） |
| ✨ Gemini | select（可见） | 同 Claude |
| 💬 ChatGPT | select（可见） | 同 Claude |
| 🔍 Google | select（隐藏） | 🏠 静态住宅 |
| 🌐 社媒电商 | select（隐藏） | 🇺🇸 美国·稳定 → 🏠 静态住宅 → 🇹🇼 台湾·稳定 → 🇬🇧 英国 |
| 🎬 4K流媒体 | select（可见，2026-12-03 新增） | ⚡ 4K高速自动 → 🇭🇰 香港 → 🇸🇬 新加坡·稳定 → 🇯🇵 日本·稳定 → 🇹🇼 台湾·稳定 → 🇺🇸 美国·稳定；另 `use` 4 家 provider |
| 📺 国外媒体 | select（隐藏） | 🇹🇼 台湾·稳定 → 🇸🇬 新加坡·稳定 → 🇯🇵 日本·稳定 → 🇺🇸 美国·稳定 → 🇭🇰 香港 → 🇬🇧 英国 |
| ✈️ 通讯 | select（隐藏） | 🇸🇬 新加坡·稳定 → ♻️ 自动·亚洲 → 🇯🇵 日本·稳定 → 🇺🇸 美国·稳定 |
| 🛠️ 开发者 | select（隐藏） | ♻️ 自动·亚洲 → 🇺🇸 美国·稳定 → 🇭🇰 香港 |
| ₿ 加密 | select（隐藏） | 🇯🇵 日本·稳定 → 🇸🇬 新加坡·稳定 → 🇹🇼 台湾·稳定 |
| 📋 全部节点（未验证候选） | select（可见） | 🇺🇸 Pulse-LA·Reality → 5 家机场节点（`use`，未验证候选） |

`use` 5 家 provider 的组：默认代理、Claude、Gemini、ChatGPT、全部节点，以及除 `⚡ 4K高速自动` 外的 10 个隐藏 url-test 池。`use` 4 家（5 家中排除 1 家）的组：🎬 4K流媒体、⚡ 4K高速自动。`🏠 静态住宅` 不使用 provider，只含 4 个显式节点。

隐藏池（`url-test`，`hidden: true`，11 个）：`♻️ 自动·亚洲`、`🇺🇸 美国·稳定`、`🇯🇵 日本·稳定`、`🇸🇬 新加坡·稳定`、`🇹🇼 台湾·稳定`、`🇭🇰 香港`、`🇬🇧 英国`、`🇺🇸 美国·全部`、`🇯🇵 日本·全部`、`🇸🇬 新加坡·全部`、`⚡ 4K高速自动`。四个 `·稳定` 池分别用 `美国一区 / 日本一区 / 新加坡一区 / 台湾一区` 过滤同一落地机房；`⚡ 4K高速自动` 用 `香港|新加坡|日本|台湾|专线|IEPL|IPLC|BGP|高速|4K|流媒体` 过滤，每 300 秒测速，只挂 5 家中的 4 家 provider、排除 1 家。旧的隐藏池 `🛟 ChatGPT·机场备用` 已不存在。

**和 Skill 默认模型的差异（重要）**：

1. 账号组拆成 **Claude / Gemini / ChatGPT 三个独立 select**，而不是全部塞进一个「住宅」组。好处是某一平台出问题时可单独换出口，不影响其它平台。Google 登录 / 账号域名（如 `accounts.google.com`、`accounts.youtube.com`）以及 `www.google.com` 先归 Gemini；`google.com` 主域兜底 / Gmail / Appspot / Blogger 等仍走 `🔍 Google → 🏠 静态住宅`。两组可各自选路，需要身份一致时选同一线路。
2. AI 组的选项顺序是**住宅三路径 + 自建中转兜底在前、机场候选在后**（`use` 5 家 provider）；`🏠 静态住宅` 本身不混入机场。选项首位是新增的 `US-住宅·专线链`（住宅链式，机场自动池作前置），其次是 `Pulse链`、`Webshare` 直连、`HK中转·美国出口`。这不是"住宅优先"的严格模型，而是"先保证能用、再逐项验收"的可用性模型。
3. 新增 **🎬 4K流媒体** 可见组：YouTube 系从 `📺 国外媒体` 拆出，头部是隐藏的 `⚡ 4K高速自动` url-test 池，再挂香港 / 新加坡 / 日本 / 台湾 / 美国稳定备选；规则层对 YouTube / googlevideo 先拦 QUIC（UDP 443）强制回落 TCP（见 §3）。
4. **支付路由已拆分**：Stripe 系 → `🚀 默认代理`，hCaptcha / Turnstile / PayPal 及部分金融域名 → `🏠 静态住宅`；当前没有 `💳 支付验证` 组（该组在 2026-12-03 的中间版本出现过，当前 profile 已移除）。该拆分不满足 §5 的"同组同出口"要求，若两个组当前出口不同，支付页可能重演双 IP 问题。
5. 新增 **₿ 加密** 组（钱包 / RPC / 行情 / DEX 前端），默认日本。
6. 「全部节点」是一个**显式候选组**，仅用于手工排查，不参与任何自动规则。
7. FlClash 的 `selected_map` 会残留改名或删除前的旧组 / 旧节点键。判断当前生效选择时，先核对组仍存在且选项在 `proxies` 或 provider 中，不能直接照抄本地数据库里的旧键。

## 3. 规则层（按优先级）

1. **支付 / 验证前置**：开头 9 条显式域名（`link.com`、`stripe-terminal-local-reader.net`、`stripe.com`、`stripe.dev`、`stripe.events`、`stripe.global`、`stripe.network`、`stripeassets.com`、`stripecdn.com`）→ `🚀 默认代理`。第 12–25 条对其中 7 个域名（6 个 Stripe 域名 + `link.com`）逐条做 `AND,((NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,…)),REJECT` + 对应域名规则的配对（均 → `🚀 默认代理`）；第 26–29 条对 `hcaptcha.com` / `hcaptcha.net` 做同样配对（→ `🏠 静态住宅`）。第 109–110 条与第 417–418 条各出现一组 `RULE-SET,rg-stripe → 🚀 默认代理` 与 `RULE-SET,rg-paypal → 🏠 静态住宅`。第 310 条 `challenges.cloudflare.com`（Turnstile）与第 315 条 `cloudflare.com` → `🏠 静态住宅`，其中 `dash.cloudflare.com`、`api.cloudflare.com`、`workers.dev`、`pages.dev`（311–314）→ `🛠️ 开发者`。第 404–416 条为金融 / 支付域名（`wise.com`、`transferwise.com`、`payoneer.com`、`airwallex.com`、`mercury.com`、`revolut.com`、`brex.com`、`venmo.com`、`paddle.com`、`lemonsqueezy.com`、`squareup.com`、`adyen.com`、`checkout.com`）→ `🏠 静态住宅`。当前 32 个 provider 中没有 `openai`，OpenAI / ChatGPT 由显式域名承担。
2. **QUIC 阻断**：80 条 `AND,((NETWORK,UDP),(DST-PORT,443),…),REJECT`，其中 76 条按 `DOMAIN-SUFFIX`、4 条按 `RULE-SET`（`claude`、`routing-ai-global`、`rg-youtube`、`rg-google`）。覆盖 Stripe / hCaptcha / Claude 系 / OpenAI 系 / Gemini 与 Google 登录及静态依赖、以及 YouTube 系（`RULE-SET,rg-youtube`、`youtube.com`、`youtu.be`、`googlevideo.com`、`ytimg.com`）等，强制回落 TCP。
3. **进程规则（78 条 `PROCESS-NAME`）**：`Grok Bot` / `Cursor` 进程规则重复出现两块（第 30–37、72–79 条，共 16 条）→ `🚀 默认代理`，配套 `cursor.com` / `cursor.sh` / `cursorapi.com` 也重复两块（38–40、80–82）→ `🚀 默认代理`。`DIRECT` 进程共 62 条，分两段：第 419–453 条（UU远程 / GameViewer / 向日葵 / ToDesk / RustDesk / TeamViewer / AnyDesk 等 35 条）与第 456–482 条（Tailscale / cloudflared / ZeroTier / 蒲公英 / 腾讯会议 / 飞书 / Lark / 钉钉 / 企业微信 / 网易 UU 等 27 条）。另有配套直连域名（网易 / 163、GameViewer、oray、ToDesk、腾讯会议、企业微信、钉钉、Steam 国区、抖音等）。`tailscale.com` 域名（第 454 条）→ `♻️ 自动·亚洲`，但 `tailscaled` 进程与 `cloudflared` / `argotunnel.com` → `DIRECT`。FlClash 必须开 `find-process-mode: always` 才能命中。
4. **账号组与静态住宅**：`claude.ai` / `claude.com` / `anthropic.com` / `claudeusercontent.com` / `clau.de` / `claude.dev` 等 → `🤖 Claude`（`RULE-SET,claude` 第 111 条同样 → `🤖 Claude`）；`chatgpt.com` / `openai.com` / `oaistatic.com` / `oaiusercontent.com` 及 `chat.com`、`sora.com`、Arkose（`client-api.arkoselabs.com` / `openai-api.arkoselabs.com`）等 → `💬 ChatGPT`；`gemini.google.com` / `gemini.google` / `aistudio.google.com` / `ai.google.dev` / `generativelanguage.googleapis.com` / `accounts.google.com` 及 Bard / Labs / NotebookLM / DeepMind 等（第 180–212、343–350 条）→ `✨ Gemini`，Google 登录、账号与静态依赖（`myaccount.google.com`、`www.google.com`、`googleapis.com`、`gstatic.com`、`recaptcha.net`、`fonts.googleapis.com` 等）也走 `✨ Gemini`。`oauth2.googleapis.com`（第 70 条）、`openai.azure.com`（83）、`RULE-SET,ai`（402，`no-resolve`）与 `RULE-SET,routing-ai-global`（275、403）以及 `DOMAIN-KEYWORD,gemini` 兜底（401）→ `🏠 静态住宅`；`gemini.com`（71）→ `🚀 默认代理`。其余 AI（Copilot、Perplexity、x.ai / grok、Mistral、Cohere、Poe、HuggingFace、OpenRouter、Groq、Replicate，以及 Windsurf、Codeium、JetBrains AI、Augment 和多数图像 / 音频 / 视频生成工具，还有 Bedrock / `cognitiveservices.azure.com` / `ai.azure.com` / `aiplatform.googleapis.com` 端点）也 → `🏠 静态住宅`；`cursor.com`、`cursor.sh`、`cursorapi.com` → `🚀 默认代理`。LinkedIn 系（84–88）、共用 SaaS 依赖（Sentry / Intercom / Auth0 / Segment / LaunchDarkly / Algolia / Statsig / Datadog 等，95–108）、金融域名（404–416）与 IP 检测站（`checkcc.org`、`ping0.cc`、`ipinfo.io`、`ippure.com`、leak 检测、STUN 等，306–339）也走 `🏠 静态住宅`。
5. **国内直连**：第 10–11 条为国内公共 DNS IP 的直连规则；`routing-private-domain`、`routing-private-ip`、`routing-ai-cn`（297–299）→ `DIRECT`。国内 AI 分两段显式 `DIRECT`（112–124 与 300–305：`deepseek.com`、`kimi.com`、`moonshot.cn`、通义、豆包、智谱、`kimi.ai`、`dashscope` 等），排在国外 AI 目录之前。飞书 / Lark 域名（276–285）、`volces.com`（286）、`local`（287）与私有网段（`192.168.0.0/16` 第 288 条，`10.0.0.0/8`、`172.16.0.0/12`、`127.0.0.0/8` 第 294–296 条）→ `DIRECT`；第 289–293 条为 5 条 SSH（TCP 22，`/32` 目标，真实 IP 不入库）→ `🛠️ 开发者`。`routing-cn-domain`（596）、`routing-cn-ip`（611、772）→ `DIRECT`；另有抖音系显式直连（591–595）以及 `snssdk.com` 与 `announce` / `torrent` / `tracker` 关键词（660–663）→ `DIRECT`。
6. **平台组**：`rg-youtube`（602）与 `youtube.com` / `youtu.be` / `googlevideo.com` / `ytimg.com`（708–711）→ `🎬 4K流媒体`（第 597–601 条先放 5 条 YouTube QUIC `REJECT`）；Netflix / Disney+ / Crunchyroll / Twitch → `📺 国外媒体`；`rg-google`（605）、`google.com`、`gmail.com`、`appspot.com`、`blogger.com` → `🔍 Google` → `🏠 静态住宅`（前面已单列的 `www.google.com`、账号登录与静态依赖走 `✨ Gemini`）；`rg-bing`、`rg-microsoft`（607–608）与 `bing.com` / `live.com` / `yahoo.com` 等 → `🚀 默认代理`；TikTok / Meta（Facebook / Instagram / WhatsApp / Threads / Messenger）/ X / CapCut / TikTok Shop / Shopify / eBay / Etsy / Pinterest / Snapchat 及 `rg-primevideo` / `rg-amazon`（506–534、609–610、670–686）→ `🌐 社媒电商`；Telegram / Discord / Line / Signal → `✈️ 通讯`（含 764–771 的 IP 规则集）；GitHub / npm / PyPI / Docker / Vercel / AWS / Azure / DigitalOcean / Vultr / Linode / Hetzner / Oracle Cloud / Cloudflare 开发域名等 → `🛠️ 开发者`（311–314、550–562、606、726–759）；钱包 / RPC / 行情 / DEX 前端 → `₿ 加密`（563–590）；Max / Peacock / Paramount+ / ESPN / Hulu / HBO / Spotify 等美区服务直接钉 `🇺🇸 美国·稳定`（535–543、698–707）；其余娱乐、新闻、工具域名（Vimeo、SoundCloud、Reddit、Wikipedia、Dropbox、Steam 等，612–659）→ `🚀 默认代理`。
7. **收尾 IP 规则与兜底**：第 762 条 `100.64.0.0/10`（Tailscale / CGNAT 网段）→ `DIRECT`；第 763 条 `rg-netflix-ip` → `📺 国外媒体`；第 764–771 条 Telegram IP 段与 `rg-telegram-ip` → `✈️ 通讯`；第 772 条 `routing-cn-ip` → `DIRECT`；最后第 773 条 `MATCH,🚀 默认代理`。

**规则集 provider**：32 个 rule-provider 中 31 个来自 `raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/...`（27 个 `domain` / 4 个 `ipcidr`，均为 `.mrs`），1 个 `ai` 来自 ACL4SSR `AI.list`（`classical` / `text`）；32 个全部被引用。顶层 `RULE-SET` 共 36 处，其中 `rg-stripe`、`rg-paypal`、`routing-ai-global`、`routing-cn-ip` 各出现 2 次；连同 4 条 QUIC `AND` 内的 `RULE-SET`（`claude`、`routing-ai-global`、`rg-youtube`、`rg-google`）共 40 处引用——全部引用中 `routing-ai-global` 3 次，`claude`、`rg-youtube`、`rg-google`、`rg-stripe`、`rg-paypal`、`routing-cn-ip` 各 2 次，其余各 1 次。profile 内路径为 `./rule-providers/<name>.mrs` 与 `./ruleset/ai.list`；运行时 `config.yaml` 指向 FlClash 缓存目录 `profiles/providers/<profile-id>/rules/<hash>`（绝对路径，不写入仓库）。

## 4. DNS（以运行时 `config.yaml` 为准，并核对 profile 与 FlClash 全局覆写）

```yaml
dns:
  enable: true
  listen: 127.0.0.1:5353
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  respect-rules: true
  fallback: null
  nameserver:
    - https://1.1.1.1/dns-query#🚀 默认代理
    - https://8.8.8.8/dns-query#🚀 默认代理
  default-nameserver: [223.5.5.5, 119.29.29.29]
  proxy-server-nameserver:
    - https://223.5.5.5/dns-query
    - https://119.29.29.29/dns-query
  direct-nameserver:
    - https://223.5.5.5/dns-query
    - https://119.29.29.29/dns-query
  direct-nameserver-follow-policy: false
  nameserver-policy:
    rule-set:routing-cn-domain,routing-private-domain,routing-ai-cn:
      - https://223.5.5.5/dns-query#DIRECT
      - https://119.29.29.29/dns-query#DIRECT
```

- **为什么 profile 与运行时不同**：当前激活 profile 自身写的是 `nameserver: https://1.1.1.1/dns-query#🏠 静态住宅` / `https://8.8.8.8/dns-query#🏠 静态住宅`，`default-nameserver`、`proxy-server-nameserver`、`direct-nameserver` 均为带 `#DIRECT` 的国内 DoH。FlClash 0.9.6 的全局 DNS 覆写启用了 `dns-override-keys`（`nameserver`、`default-nameserver`、`proxy-server-nameserver`、`direct-nameserver`、`nameserver-policy`、`enhanced-mode`、`fake-ip-range`）。客户端保存的覆写值把 `nameserver` 改成 `#🚀 默认代理`、`default-nameserver` 改成纯 IP `[223.5.5.5, 119.29.29.29]`、`proxy-server-nameserver` / `direct-nameserver` 改成不带 `#DIRECT` 的国内 DoH；覆写里的 `nameserver-policy` 为空对象 `{}`，而运行时 `config.yaml` 仍保留 profile 的 `#DIRECT` policy（未被清空）。运行时还带有 `use-hosts: true`、`use-system-hosts: true`、`fake-ip-ttl: 1`、`ipv6-timeout: 100`、`fallback: null`、`fallback-filter` 等键；`fake-ip-filter` 与 profile 同为 39 项。
- 国外 DoH 经**默认代理**发出，不绑死某一个固定节点；但解析可用性仍依赖默认代理当前出口，整组不可用时 DNS 也会受影响，换线路后需重新验证解析。
- 代理服务器域名解析（`proxy-server-nameserver`）与直连解析（`direct-nameserver`）用国内 DoH；`nameserver-policy` 把 `rule-set:routing-cn-domain,routing-private-domain,routing-ai-cn` 指到国内 DoH `#DIRECT`。`fake-ip-filter`（39 项）包含 `rule-set:routing-cn-domain`、`+.ts.net`、`+.argotunnel.com` 等。
- **踩过的坑**：曾把 `nameserver` 写成 `https://1.1.1.1/dns-query#🏠 美国住宅`；激活 profile 里现在仍是 `#🏠 静态住宅`，只靠 FlClash 全局覆写才在运行时变成 `#🚀 默认代理`。一旦关闭全局覆写、换客户端导入或只看 profile 本身，DNS 会回到指向住宅组；若住宅组当时不可达，可能重演"打开 TUN 后整机断网"。**建议把 profile 自身的 `nameserver` 也改为 `#🚀 默认代理`，让 profile 与运行时一致**；不要依赖某个客户端的一次性覆写（本次未改动本机 profile）。

## 5. 验收与已知限制

必测顺序（缺一项就不能算完成）：

1. 出口：`curl -x http://127.0.0.1:7890 https://ipinfo.io/json`，确认国家与 IP。
2. DNS：`dig @127.0.0.1 -p 5353 <域名>`，确认有响应且解析路径符合预期。
3. 账号站点：Claude / ChatGPT / Gemini 各打开一次并完成一次真实动作。
4. 支付站点：`stripe.com`、`dashboard.stripe.com`、`api.stripe.com`、`js.stripe.com` 逐个 curl，要求不是 `code=000`。
5. 其它支付：`paypal.com`、`wise.com`、`payoneer.com`、`airwallex.com`。
6. 4K / 流媒体（启用 4K 组时）：确认 YouTube / `googlevideo.com` 命中 `🎬 4K流媒体`，UDP 443 被 `REJECT` 后回落 TCP，并实际测试起播与 4K 播放；本次只核对配置结构，未做速度实测。

**已知限制（沿用 2026-12-02/03 实测记录）**：

- **支付页必须同组同出口。** 2026-12-02 发现原配置里 Stripe 走「默认代理」、hCaptcha 走「静态住宅」，同一个支付页的支付请求与验证请求来自两个 IP，hCaptcha 反复验证、Stripe 卡住。2026-12-03 的中间备份里出现过单独的 `💳 支付验证` 组，把 Stripe 全系（`stripe.com` / `dev` / `events` / `global` / `network` / `assets` / `cdn` / `link.com`）、`hcaptcha.com`、`hcaptcha.net`、`challenges.cloudflare.com`（Turnstile）、`rg-stripe`、`rg-paypal` 全部指向它；但当前 profile（最后修改于 2026-12-03）已移除该组，恢复为 Stripe 系 → `🚀 默认代理`、hCaptcha / Turnstile / PayPal → `🏠 静态住宅` 的拆分。**这不是统一出口**：若默认代理与静态住宅当前出口不同，两个 IP 的问题会重现；需要同组同出口时，把相关域名收敛到一个 select 组并固定到同一个已验收落地，不要只改规则名。
- **Stripe 拒绝的是落地 IP，不是规则。** 2026-12-02 实测：美国住宅落地（Wave Broadband）对 hCaptcha（`checksiteconfig` → `pass:true`）、PayPal（302）、Google（200）全部正常，唯独 Stripe 在 TLS 握手后被切断（curl `SSL_ERROR_SYSCALL`、openssl 发真实 GET 无任何响应）。同一台机器上 `Pulse-LA·Reality` 直连出口对 `stripe.com`、`js.stripe.com`、`checkout.stripe.com`、`dashboard.stripe.com` 全部 200/302，约 2 秒。换组名、加规则都绕不过去，只能换落地。
- 香港中转（`HK中转·美国出口`）实测连 `api.hcaptcha.com` 都超时，不能进支付组候选。
- 换落地时注意：节点名不等于落地。两个名字不同的「住宅」节点可能共用同一 `server:port`，实际是同一个出口——先比对 `proxies` 的 `server`/`port`，再谈"换节点"。排查支付站点的顺序是：先确认同组同 IP，再逐个落地复测，最后才动规则。
- 把住宅组切到「美国·全部」这类大池，会因节点质量参差导致大面积超时；账号组应固定在少数已验收的出口上。
- 新增的 `US-住宅·专线链` 只核对了结构（住宅 SOCKS5 + 自动·亚洲前置），未记录其出口 IP、住宅分类或稳定性实测；不要因为排在选项首位就当作已验证住宅落地。
- 2026-12-03 新增的 4K 组用 `⚡ 4K高速自动`（url-test，排除 5 家中的 1 家 provider）+ 地区稳定池，并在规则前拦截 QUIC；这是结构变化，实际速率与 4K 起播需按上面第 6 项实测，不能仅凭配置判定。
- FlClash 的 TUN 开关由客户端控制，`config.yaml` 里的 `tun.enable` 不总是最终状态；排查"开 TUN 就断网"时先看 DNS 组和 fake-ip 设置。

## 6. 怎么用这份基线

- 拿来对照：先跑 `python3 scripts/build_profile.py answers.yaml --values values.env -o profile.yaml`，再和本文件的组表逐行比对。
- 想复刻"AI 三独立组"：在 `answers.yaml` 里把 `group_names` 增加 `claude` / `gemini`，并在 `categories` 里给出各自的出口顺序；住宅路径放前、机场候选放后。
- 更新本文件时只做脱敏结构提取：不要把订阅链接、节点凭据、UUID、真实 IP 或设备路径提交进仓库；新增的落地可用性结论必须有实测记录。
- 不想改动生成器：直接把本文件当验收清单，按第 5 节逐项测自己的配置。
