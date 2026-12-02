# 实测基线 · 2026-12-02（FlClash / mihomo）

这份文件记录一套**正在使用、可联网验证**的分流配置结构，用于校准 Skill 生成的默认模型与文档。
它只记录**结构与策略**：订阅链接、UUID、住宅账号、真实 IP 全部省略，不随仓库分发。

- 客户端：FlClash（mihomo 内核），mixed-port `7890`，DNS `127.0.0.1:5353`（fake-ip）
- 节点来源：5 个 `proxy-providers`（机场订阅）+ 3 类自建/住宅节点
- 规则：39 处 `RULE-SET`，主要来自 MetaCubeX `meta-rules-dat`，少量 `claude` / `ai` / `routing-ai-*`

## 1. 节点层（四类，全部可被分组引用）

| 类别 | 入口 | 出口特征 | 用途 |
|---|---|---|---|
| 住宅直连 | 住宅 SOCKS5，无 `dialer-proxy` | 住宅 IP | AI 账号路径候选 |
| 住宅链式 | 住宅 SOCKS5，`dialer-proxy` 经自建 Reality | 住宅 IP（入口经中转） | 住宅不可直连时的替代 |
| 自建中转 | VLESS-Reality（TCP+TLS，`xtls-rprx-vision`，`support-x25519mlkem768`） | 美国机房 IP | 机场全挂时的兜底出口 |
| 机场节点 | 5 家订阅，`·稳定` 池按同一落地机房过滤 | 机场 IP，按地区 | 一般浏览 / 流媒体 / 非账号敏感业务 |

**结论：住宅路径是"候选"，不是"保证"。** 节点名带「住宅」不等于真住宅；只有实测出口 IP 与住宅账号一致时才算。

## 2. 分组（12 个可见组 + 11 个隐藏池）

| 组 | 类型 | 默认出口 | 备选顺序 |
|---|---|---|---|
| 🚀 默认代理 | select | ♻️ 自动·亚洲 | 美国·稳定 → 美国·全部 → 日本·稳定 → 日本·全部 → 新加坡·稳定 → 新加坡·全部 → 台湾·稳定 → 香港 → 英国 → 全部节点 |
| 🏠 静态住宅 | select | 🇺🇸 HK中转·美国出口 | US-住宅·Pulse链 → US-住宅·Webshare |
| 🤖 Claude | select | 🇺🇸 HK中转·美国出口 | 住宅三路径在前，机场候选在后（未验证） |
| ✨ Gemini | select | 🇺🇸 HK中转·美国出口 | 同 Claude |
| 💬 ChatGPT | select | 🇺🇸 HK中转·美国出口 | 同 Claude |
| 🔍 Google | select（隐藏） | 🏠 静态住宅 | — |
| 🌐 社媒电商 | select（隐藏） | 🇺🇸 美国·稳定 | 🏠 静态住宅 → 台湾·稳定 → 英国 |
| 📺 国外媒体 | select（隐藏） | 台湾·稳定 | 新加坡·稳定 → 日本·稳定 → 美国·稳定 → 香港 → 英国 |
| ✈️ 通讯 | select（隐藏） | 新加坡·稳定 | ♻️ 自动·亚洲 → 日本·稳定 → 美国·稳定 |
| 🛠️ 开发者 | select（隐藏） | ♻️ 自动·亚洲 | 美国·稳定 → 香港 |
| ₿ 加密 | select（隐藏） | 日本·稳定 | 新加坡·稳定 → 台湾·稳定 |
| 📋 全部节点（未验证候选） | select | 手动 | 自建 Reality + 5 家机场全部节点 |

隐藏池（`url-test`，界面不显示）：`♻️ 自动·亚洲`、`🇺🇸/🇯🇵/🇸🇬/🇹🇼 ·稳定`、`🇺🇸/🇯🇵/🇸🇬 ·全部`、`🇭🇰 香港`、`🇬🇧 英国`、`🛟 ChatGPT·机场备用`。

**和 Skill 默认模型的差异（重要）**：

1. 账号组拆成 **Claude / Gemini / ChatGPT 三个独立 select**，而不是全部塞进一个「住宅」组。好处是某一平台出问题时可单独换出口，不影响其它平台。
2. AI 组的选项顺序是**住宅三路径在前、机场候选在后**，默认落在自建中转（美国出口）。这不是"住宅优先"的严格模型，而是"先保证能用、再逐项验收"的可用性模型。
3. 新增 **₿ 加密** 组（钱包 / RPC / 行情 / DEX 前端），默认日本。
4. 「全部节点」是一个**显式候选组**，用来手工排查，不参与任何自动规则。

## 3. 规则层（按优先级）

1. **QUIC 阻断**：`AND,((NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,<域名>)),REJECT`，覆盖 Stripe / Claude / OpenAI / Gemini 等，强制回落 TCP。
2. **支付优先**：`DOMAIN-SUFFIX,stripe.com → 🚀 默认代理`、`RULE-SET,rg-paypal`，排在 OpenAI / Claude 规则集之前，避免被 AI 规则集吞掉。
3. **账号组**：`claude.ai` / `claude.com` / `anthropic.com` / `claudeusercontent.com` → 🤖 Claude；`chatgpt.com` / `openai.com` / `oai*` → 💬 ChatGPT；`gemini.google*` / `aistudio.google.com` / `generativelanguage.googleapis.com` → ✨ Gemini。
4. **进程规则**：Cursor / Grok Bot 等桌面端按 `PROCESS-NAME` 路由；直连类软件（远程桌面、会议、协同办公）按进程 `DIRECT`，排在 AI 规则之后。
5. **国内直连**：`geosite:cn` / `geoip:cn` / 国内 DoH IP 直连，`routing-ai-cn` 先于国外 AI。
6. **MATCH 兜底** → 🚀 默认代理。

规则集来源统一为 `https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/...`，本地缓存于 `profiles/providers/<profile-id>/rules/`。

## 4. DNS（以运行时 `config.yaml` 为准）

```yaml
dns:
  enable: true
  listen: 127.0.0.1:5353
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  respect-rules: true
  nameserver:
    - https://1.1.1.1/dns-query#🚀 默认代理
    - https://8.8.8.8/dns-query#🚀 默认代理
  fallback: null
```

- 国外 DoH 经**默认代理**发出，不绑死某一个节点组：默认代理换线路时，DNS 不会跟着断。
- 代理服务器域名解析（`proxy-server-nameserver`）必须直连，用国内 DoH，避免"解析代理域名又走代理"的循环。
- **踩过的坑**：曾把 `nameserver` 写成 `https://1.1.1.1/dns-query#🏠 美国住宅`。当住宅节点不可达时，DNS 先死，表现是"打开 TUN 后整机断网"。DNS 组不要绑在可能失效的组上。

## 5. 验收与已知限制

必测顺序（缺一项就不能算完成）：

1. 出口：`curl -x http://127.0.0.1:7890 https://ipinfo.io/json`，确认国家与 IP。
2. DNS：`dig @127.0.0.1 -p 5353 <域名>`，确认有响应且解析路径符合预期。
3. 账号站点：Claude / ChatGPT / Gemini 各打开一次并完成一次真实动作。
4. 支付站点：`stripe.com`、`dashboard.stripe.com`、`api.stripe.com`、`js.stripe.com` 逐个 curl，要求不是 `code=000`。
5. 其它支付：`paypal.com`、`wise.com`、`payoneer.com`、`airwallex.com`。

**已知限制（2026-12 实测）**：

- **支付页必须同组同出口。** 原基线里 Stripe 走「默认代理」、hCaptcha 走「静态住宅」，同一个支付页的支付请求与验证请求来自两个 IP，hCaptcha 反复验证、Stripe 卡住。正确做法是单独建一个支付组，把 Stripe 全系（`stripe.com` / `dev` / `events` / `global` / `network` / `assets` / `cdn` / `link.com`）、`hcaptcha.com`、`hcaptcha.net`、`challenges.cloudflare.com`（Turnstile）、`rg-stripe`、`rg-paypal` 全部指向它。
- **Stripe 拒绝的是落地 IP，不是规则。** 2026-12-02 实测：美国住宅落地（Wave Broadband）对 hCaptcha（`checksiteconfig` → `pass:true`）、PayPal（302）、Google（200）全部正常，唯独 Stripe 在 TLS 握手后被切断（curl `SSL_ERROR_SYSCALL`、openssl 发真实 GET 无任何响应）。同一台机器上 `Pulse-LA·Reality` 直连出口对 `stripe.com`、`js.stripe.com`、`checkout.stripe.com`、`dashboard.stripe.com` 全部 200/302，约 2 秒。换组名、加规则都绕不过去，只能换落地。
- 香港中转（`HK中转·美国出口`）实测连 `api.hcaptcha.com` 都超时，不能进支付组候选。
- 换落地时注意：节点名不等于落地。两个名字不同的「住宅」节点可能共用同一 `server:port`，实际是同一个出口——先比对 `proxies` 的 `server`/`port`，再谈"换节点"。排查支付站点的顺序是：先确认同组同 IP，再逐个落地复测，最后才动规则。
- 把住宅组切到「美国·全部」这类大池，会因节点质量参差导致大面积超时；账号组应固定在少数已验收的出口上。
- FlClash 的 TUN 开关由客户端控制，`config.yaml` 里的 `tun.enable` 不总是最终状态；排查"开 TUN 就断网"时先看 DNS 组和 fake-ip 设置。

## 6. 怎么用这份基线

- 拿来对照：先跑 `python3 scripts/build_profile.py answers.yaml --values values.env -o profile.yaml`，再和本文件的组表逐行比对。
- 想复刻"AI 三独立组"：在 `answers.yaml` 里把 `group_names` 增加 `claude` / `gemini`，并在 `categories` 里给出各自的出口顺序；住宅路径放前、机场候选放后。
- 不想改动生成器：直接把本文件当验收清单，按第 5 节逐项测自己的配置。
