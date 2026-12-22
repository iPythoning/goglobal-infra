# GoGlobal Infra

[内容站](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **从 GitHub 过来？先去官方入口，别在这里猜怎么装。**
> 实战页与「复制给智能体」的一键指令 → https://ipythoning.github.io/goglobal-infra/#agent-prompt
> 固定版本安装包 + SHA-256 校验 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz
>
> 安装包与校验值就在本仓库 `docs/downloads/`；客户端教程与验收记录在官网实战页，两边指向同一个版本号。

面向**网络封锁 / 强审查地区**用户的出海网络基础设施：用可审阅的 mihomo / Clash 分流，把海外大模型与社媒走对的出口，并把 DNS、WebRTC、时区等环境信号拆开验收——**不承诺零封号、不承诺匿名、不承诺零中断**。

主 Skill：[goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)（与兼容层 [flclash-ai-privacy](skills/flclash-ai-privacy/SKILL.md) 并存）。

---

## 痛点 Pain

在中国大陆、伊朗、俄罗斯、越南、缅甸、部分中东与中亚等**封锁或强审查地区**，访问 ChatGPT / Claude / Gemini、X / Instagram / TikTok / LinkedIn、Telegram / Discord 时，常见问题不是「连不上」这么简单，而是：

| 痛点 | 现象 | 为何伤账号 / 可用性 |
| --- | --- | --- |
| 机房 / 共享 VPN 出口 | 一开 Claude 就 CAPTCHA、拒登、二次验证 | 平台把数据中心 IP、WARP、廉价共享节点当高风险 |
| DNS 泄漏 | 代理开着，解析仍走当地运营商 | 出口在美国、解析在国内 → 环境自相矛盾 |
| WebRTC / IPv6 旁路 | 浏览器暴露真实公网或另一条代理 | 「页面 IP」和「业务 IP」不一致 |
| 全流量同一个机场节点 | AI、支付、TikTok、Netflix 全绑一条线 | 地区错配（如 TikTok 经香港）、风控与卡顿叠加 |
| ChatGPT 一直 reconnecting | QUIC / 节点漂移 / 无固定 IPv4 | 会话反复断开，排查成本高 |
| Reality 被墙 | TCP/TLS 握手直接失败 | 只换节点不换策略，越换越乱 |
| 环境指纹冲突 | 时区 UTC+8、语言 zh-CN、字体、中转 Base URL | IPPure / CheckCC 一类工具会打出「中国用户」高分 |
| 「住宅」名不副实 | 节点名叫住宅，实际是机房或污染池 | 短测能通，账号长测仍触发风控 |

公开资料侧：Anthropic 明确列出**不支持地区**，并可能因「从不支持地区创建账号」等处理账号；社区检测页（如 [IPPure Claude 检测](https://ippure.com/claude.html)、[CheckCC](https://checkcc.org)）把出口、DNS、WebRTC、时区、语言、字体拆成可复核信号。本仓只教你**如何把这些信号测清楚并分开修**，不声称能绕过各平台服务条款或地区政策。

---

## 实测基线 Baseline（2026-12，更新至 2026-12-16）

仓库不只有"理想模型"，也记录一套**正在使用、结构已核对**的分流结构；落地可用性以标注的实测日期为准。完整对照见
[references/live-baseline-2026-12.md](skills/goglobal-proxy-routing/references/live-baseline-2026-12.md)（只写结构与策略，不含订阅链接、UUID、真实 IP）。

| 组 | 选项顺序（非当前选中，首项在前） | 说明 |
| --- | --- | --- |
| 🚀 默认代理 | ♻️ 自动·亚洲 | 漏网之鱼、一般国外网站 |
| 🏠 静态住宅 | 住宅三路径 + 自建中转兜底 | 专线链 / Pulse链 / Webshare 直连 + HK 中转兜底 |
| 🤖 Claude | 住宅路径优先，机场候选在后 | 独立出口，出问题只换这一组 |
| ✨ Gemini | 同 Claude | Google 登录 / 账号域名也走此组；`www.google.com` 也先走 Gemini |
| 💬 ChatGPT | 同 Claude | 机场候选直接挂在组内（未验证），已无独立隐藏备用池 |
| 🔍 Google | 🏠 静态住宅 | `google.com` 主域 / Gmail / Appspot / Blogger 兜底（`www.google.com`、账号与静态依赖走 Gemini；不含 YouTube） |
| 🌐 社媒电商 | 🇺🇸 美国·稳定 | 排除香港与误判出口 |
| 🎬 4K流媒体 | ⚡ 4K高速自动 | 2026-12-03 新增：YouTube / googlevideo，QUIC 阻断 + 地区稳定池备选 |
| 📺 国外媒体 | 台湾·稳定 | Netflix / Disney+ / Twitch（YouTube 已拆到 4K 组） |
| ✈️ 通讯 | 新加坡·稳定 | Telegram / Discord / Line |
| 🛠️ 开发者 | ♻️ 自动·亚洲 | GitHub / npm / PyPI |
| ₿ 加密 | 日本·稳定 | 钱包 / RPC / 行情 / DEX 前端 |
| 📋 全部节点 | 手动 | 显式候选池，只用于排查 |

两条路线并存：

- **严格住宅模型**（`build_profile.py` 默认输出）：AI 账号组只放落地同一住宅 IP 的线路，机场一律不进。
- **实测可用模型**（本基线）：AI 拆成 Claude / Gemini / ChatGPT 三个独立 select，住宅路径在前、机场候选在后；另有 4K 流媒体组、拆分支付路由（Stripe → 默认代理，hCaptcha / Turnstile / PayPal → 静态住宅，需注意同组同出口限制），以及 FlClash 全局 DNS 覆写把运行时 nameserver 绑回默认代理。先保证能用，再用验收清单逐项判定。

选择哪条取决于你的目标：账号安全优先选严格模型；"先跑通再优化"选实测模型。**两者都不承诺解锁或零封号。**

---

## 功能 Feature

- **业务分流，而不是一把梭**：Claude / LinkedIn / 支付 → 同一美国静态住宅；ChatGPT → 固定美国 VPS；社媒、流媒体、通讯、开发者按地区进不同组。
- **不变量自动检查**：住宅组不能混进机场；共享/免费订阅不能进 ChatGPT 备用；DNS 无 fallback；Stripe/PayPal 优先于 OpenAI 规则集。
- **向导 + 私有目录**：`setup_wizard.py` 隐藏输入机密；全部私货进 `~/.config/goglobal-proxy/`，不进 git。
- **S8 验收**：`acceptance.py` 对齐 IPPure 口径；内置 CheckCC v1.1.1 同源环境页（`assets/envcheck/`）。
- **Reality 被墙手册**：物理网卡探测、换端口/SNI/Hysteria2、CDN、换 IP、3x-ui 只读导入。
- **可选 cfg-hub**：Cloudflare Worker 在线订阅与一键部署脚本（密钥不打印）。
- **跨客户端**：macOS / Windows / Android / iOS 选线说明；默认 TUN 开、系统代理关（CLI 勿乱导出 `HTTPS_PROXY`）。

---

## 优势 Advantage

| 对比常见做法 | 本 Skill |
| --- | --- |
| 全局 VPN / 单一节点 | 按平台服务地区拆组，失败不静默落到未验证出口 |
| 只看「IP 国家」 | 同时验收 DNS、WebRTC、TUN、时区、语言、字体 |
| 文档教你手改 YAML | Agent 可读 Skill：S0–S9 可续跑，生成后先审再应用 |
| 凭感觉换节点 | `check_invariants` + doctor / validate / acceptance 分层证据 |
| 把检测分数当目标 | **不改字体去刷分**；网络层与环境层分开，分数只作参考 |

---

## 案例 Case

### 1) IPPure · Claude 访问环境检测

实测页：[https://ippure.com/claude.html](https://ippure.com/claude.html)

在本 Skill 验收流程下的一次**脱敏截图**（出口 IP 已打码；字体等本地信号仍可能加分，属预期）：

![IPPure Claude 环境检测：美国出口、无 WebRTC 实 IP、DNS 无国内解析器、综合低风险](docs/assets/cases/ippure-claude-acceptance.jpg)

可读信号（与截图一致）：

- `claude.ai` 出口落在美国（Ashburn 一带）
- WebRTC：**未发现真实 IP 泄漏**
- DNS：列表均为海外解析器，**无国内运营商 DNS**
- 综合约 **22 / 100 · 低风险**；剩余高权重项多为**本机中文字体**等设备层，需与网络分流分开处理

### 2) CheckCC · Claude 环境指纹

实测页：[https://checkcc.org](https://checkcc.org)

CheckCC 把时区、语言、字体、出口、WebRTC、DNS、可达性等拆成数十项信号并加权。本 Skill 将同口径逻辑落到本地 `acceptance.py envcheck`（MIT，署名见 Skill 内 `THIRD_PARTY/`），并保留 checkcc.org / ippure.com 作**外部交叉验证**（二者流量走美国住宅组）。

> 案例只证明「某次环境检测的网络层结果」，**不能**证明长期稳定、住宅纯净度或账号安全。

---

## 收益 Benefit

- 少踩「能打开网页但账号反复风控」的坑：出口、DNS、WebRTC 分开验。
- ChatGPT / Claude / 社媒 / 支付不再抢同一条脏线。
- Reality 被墙时有可执行手册，而不是无限换机场。
- Agent 可带新手从安装客户端走到 S8 验收；旧配置可保留订阅与无关分流。

---

## 价值 Value

把「出海网络」从玄学配置变成**可复现的工程**：规则可审、机密本地、验收有对照页、限制写在文档里。适合外贸、内容、开发与团队在封锁环境下**稳定使用海外大模型与社媒**，同时清楚：平台政策与设备指纹仍可能独立触发限制。

---

## 如何应用 How to apply

### 1. 安装 Skill（推荐）

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

Codex / Cursor / OpenCode / Copilot 将 `--agent` 换成对应值。国内起步、离线包、各端客户端见 [install.md](skills/goglobal-proxy-routing/references/install.md)。

然后对 Agent 说：**「用 goglobal-proxy-routing 带我从零配置」**（S0–S9）。

### 2. 或只用向导

```sh
python3 -m pip install pyyaml
cd skills/goglobal-proxy-routing
python3 scripts/setup_wizard.py
python3 scripts/validate.py ~/.config/goglobal-proxy/profile.<时间>.yaml \
  ~/.config/goglobal-proxy/values.env --fetch-core
```

导入客户端后跑验收：

```sh
python3 scripts/acceptance.py          # 默认只读报告
# 外部对照：浏览器打开 ippure.com/claude.html 与 checkcc.org
```

### 3. 从哪里开始

| 目标 | 入口 |
| --- | --- |
| 主 Skill（分流 + 验收） | [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md) |
| 兼容旧工作流 | [flclash-ai-privacy](skills/flclash-ai-privacy/SKILL.md) |
| 从零安装客户端 | [中文教程](docs/tutorial.zh-CN.md) · [English](docs/tutorial.en.md) |
| 历史排障 | [进阶 / 案例](docs/advanced-routing.zh-CN.md) |

本仓案例实测客户端之一：macOS / FlClash **0.8.98**；其他客户端需按兼容性自行验收。

---

## 分流一览（优化展示）

默认 9 个可见组（名称与出口可在 `answers.yaml` 改；地区池 `hidden`）：

```mermaid
flowchart TB
  subgraph clients[终端]
    B[浏览器 / AI CLI / App]
  end
  B --> T[系统代理或 TUN]
  T --> R{业务规则 · 有序匹配}
  R --> RES[🏠 美国住宅<br/>Claude · LinkedIn · 支付 · 检测站]
  R --> GPT[🤖 ChatGPT<br/>固定美国 VPS]
  R --> GOOG[🔍 Google]
  R --> SOC[🌐 社媒电商<br/>X / Meta / TikTok / Amazon]
  R --> MEDIA[📺 国外媒体<br/>YouTube / Netflix …]
  R --> TEL[✈️ 通讯<br/>Telegram / Discord …]
  R --> DEV[🛠️ 开发者<br/>GitHub / npm …]
  R --> DEF[🚀 默认代理<br/>其余国外流量]
  R --> MAN[🔧 手动选节点]
  RES --> IP[(同一静态住宅 IP)]
  GPT --> VPS[(固定 VPS IPv4)]
```

| 组 | 典型流量 | 默认出口策略 |
| --- | --- | --- |
| 🏠 美国住宅 | 海外 AI、LinkedIn、支付、IPPure/CheckCC | 仅同一住宅落地（可含中转链） |
| 🤖 ChatGPT | OpenAI | 自建 VPS；机场备用无香港 |
| 🔍 Google | Google（不含 YouTube） | 美国住宅 |
| 🌐 社媒电商 | X / Meta / TikTok / Amazon | 美国·稳定（排除香港等误判出口） |
| 📺 国外媒体 | YouTube / Netflix / Disney+ / Twitch | 台湾·稳定等（可配） |
| ✈️ 通讯 | Telegram / Discord / Line | 新加坡·稳定等 |
| 🛠️ 开发者 | GitHub / Docker / npm / PyPI | 亚洲自动 |
| 🚀 默认代理 | 其余国外站 | 亚洲自动 |
| 🔧 手动 | 调试 | 自选 |

大陆 AI / `geosite:cn` 等走 DIRECT（见模块 `modules/`）。DNS：国外 DoH 经住宅组，国内 DoH 解析大陆域名，**不配 fallback**。

---

## 结论边界

- 一次低风险分数 ≠ 账号安全；字体、支付地、设备指纹可能单独加分。
- 节点名称里的「住宅」≠ 真实住宅属性。
- 公开仓库只有占位符；订阅、UUID、Reality 密钥、私人域名不得提交。
- 检测站与本仓无官方联合保证。

## 来源

[FlClash](https://github.com/chen08209/FlClash) · [Mihomo](https://wiki.metacubex.one/en/config/) · [ACL4SSR](https://github.com/ACL4SSR/ACL4SSR) · [IPPure](https://ippure.com/claude.html) · [CheckCC](https://checkcc.org) · [FuckClaude](https://github.com/LinXiaoTao/FuckClaude)

仓库：[iPythoning/goglobal-infra](https://github.com/iPythoning/goglobal-infra) · 相关：[shop.paibao.ai](https://shop.paibao.ai)

## 维护内容站

```sh
python3 -m pip install -r requirements.txt
python3 scripts/build_site.py --config site.json
```

`site.json` 为站点元数据唯一来源；GitHub Pages 使用 `main` 的 `/docs`。

## License

MIT with an additional No-Claude restriction. See [LICENSE](LICENSE). Versions published before this change remain available under the MIT License.
