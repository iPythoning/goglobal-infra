# goglobal-proxy-routing · AI 分流 + 按平台地区分流（mihomo / FlClash / Clash Verge Rev）

> 一份可安装的 Skill：任何能在你电脑上跑命令的 Agent 都能用它生成、校验、安装并逐项排查一整套代理分流配置。仓库里只有占位符，你的 IP、账号、密码、订阅链接只放在本地 `values.env`。

## 完整特性列表

### 引导与安全
- **S0–S9 分阶段、可恢复**：一步一问；进度在 `~/.config/goglobal-proxy/state.json`，换 Agent 也能接着走（`state.py`）
- **能力档位**：chat-only（只给可复制命令）/ shell / computer-use；支付、登录、验证码、2FA、装 App 为真人步骤
- **机密两种模式**：默认严格（隐藏输入 / 本地私有文件，Agent 看不到）；可选粘贴到聊天（先提示风险）
- **私有目录**：`~/.config/goglobal-proxy/`（answers、values.env、vps/、keys/、cfg-hub/、reports/…），0700/0600；脚本拒绝写进 Skill 目录或 git 树
- **不保证不封号**：每项只报 verified / failed / not exercised

### 国内起步与安装（S0）
- **GitHub Pages 一键安装（单一来源，脚本自动校验 SHA-256）**：https://ipythoning.github.io/goglobal-infra/downloads/ ——`curl … | sh`、PowerShell `irm … | iex`，自动校验 SHA-256；目录页列出各版本与校验值
- 另一条路径（GitHub + npm）：`npx skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing`（Claude Code / Codex / Cursor / OpenCode / Copilot）
- 国内无代理时：先买临时机场 → 装客户端 → 再装 Agent/Skill；npmmirror / 清华·阿里 pip；离线 tar + sha256；`share_page.py` 静态分享页（可选二维码）
- 详见 [references/install.md](references/install.md)

### 多端客户端（S1）
- 图文指南：[references/clients/](references/clients/README.md)
  - **iPhone / iPad**：主推 **Shadowrocket**（约 $2.99，扫码 / 粘贴订阅）；免费 Clash Mi（完整 mihomo）、Streisand；付费备选 Stash
  - **Android**：FlClash APK
  - **Windows / macOS / Linux**：FlClash（Clash Verge Rev 亦可）
  - **OpenWrt**：OpenClash；**软路由**（iStoreOS / ImmortalWrt）：OpenClash，备选 homeproxy
  - **电视盒 / Android TV**：优先整网走软路由网关，否则装 FlClash
- **默认：TUN / VPN 开、系统代理关、Rule 模式**；不需要越狱 / Root
- cfg-hub：**管理页无内置二维码**；`deploy.py --qr` 或本机生成；Shadowrocket 可扫完整 `/sub/` URL；禁止把订阅 URL 丢给陌生在线转码站
- 导入后三步冒烟（trace `loc≠CN`、Claude 出口=住宅 IP、₿ 加密不选香港）

### 采购推荐（S2）
- 缺机场 / 住宅 IP / VPS 时展示作者推广链接与购买清单（仅 `references/recommendations.yaml`；测试禁止外泄 affiliate URL）
- 无住宅出口时禁止打开 AI 模块（AI 不得走机场）

### 自建 VPS（S3–S4，`vps_wizard.py`）
- 角色：`residential_relay` / `chatgpt` / `both`；可选 **Hysteria2** 备用入站
- 流程：`keygen → template/intake → copy-id → identity（TOFU）→ check（只读）→ deploy（先列改动，--confirm 才执行）→ apply`
- Debian 12/13、Ubuntu 22.04/24.04；已有 3x-ui/xray 默认拒绝；不开 HTTP 订阅端口
- Reality：避开滥用 SNI；Xray ≥ 26.9.8 强制 ML-KEM（需 go1.26+ mihomo）
- 改编自 **CCBaga** ccbaga-network（MIT，见 [THIRD_PARTY](THIRD_PARTY/README.md)）；**不**引入其 providers.json / 购买链接

### 配置生成与硬不变量（S5）
- `setup_wizard.py`：套餐 1–4、中文国家名、隐藏输入机密、自动生成 CONTROLLER_SECRET
- `build_profile.py` / `render_profile.py`：answers + 插件模块 + values → 完整 mihomo YAML
- **硬规则**（`check_invariants.py`，不可静默放宽）：
  - 🏠 美国住宅 **只有** 落地同一美国静态住宅 IP 的线路（服务端中转或 dialer-proxy 链）；无机场 / 自动 / DIRECT
  - 所有 AI（含 Bedrock / Azure OpenAI / Vertex AI）+ LinkedIn + 支付 + IP 检测 → 🏠
  - ChatGPT → 自建固定 IPv4；机场备用隐藏且无香港；免费/公共订阅 `shared: true` 永不进备用
  - TikTok 永不香港（及误判出口）；QUIC/UDP 443 对 OpenAI/Claude/Google-auth 拒绝
  - DNS：国外 DoH 经 🏠；国内 DoH 仅 cn/private 规则集（`rule-set:` nameserver-policy，不再依赖 geodata）；`respect-rules`；无 fallback；ipv6 关
- `validate.py --fetch-core`：固定版本 mihomo + SHA-256（`mihomo_core.py`）
- 插件模块：`modules/`（base / ai / chatgpt / social / streaming / telecom / dev / crypto / adblock / direct-apps）
- **直连应用 `direct-apps`（默认开）**：UU远程、向日葵、ToDesk、RustDesk、TeamViewer、AnyDesk、Parsec、Tailscale、ZeroTier、蒲公英、腾讯会议、飞书、钉钉、企业微信、UU加速器 按 `PROCESS-NAME` 直连 + 国内服务域名直连，保证 P2P / UDP 打洞；排在所有 AI / 住宅 / LinkedIn / 支付规则**之后**（测试保证不遮挡）；`find-process-mode: always`；远程桌面域名进 fake-ip-filter。手机上进程规则不生效，只有域名部分有效。排查见 [troubleshooting.md §21](references/troubleshooting.md)
- **规则集卫生（v2026.10.17.2）**：OpenAI / Claude 改用 MetaCubeX `geosite/openai.mrs`、`geosite/anthropic.mrs`（去掉 blackmatrix7 列表里的 Vultr ASN / DigitalOcean IP）；ChatGPT 登录的 Arkose 域名显式走 🤖 ChatGPT；sentry / intercom / statsig / auth0 / segment / cloudflareinsights 等共享第三方走 🏠 住宅；IP 规则集全部 `no-resolve`；AI 规则集与住宅 Google 按规则集屏蔽 QUIC（YouTube 不受影响）；每个分组 `empty-fallback: REJECT`（组空了拒绝而不是悄悄直连，需 mihomo ≥ v1.19.27）；Z.ai（智谱海外版，新加坡托管）归住宅；`ruleset_snapshot.py` 用真实规则集做仿真并找出死规则；`doctor.py` 新增规则集下载状态、空组和 FlClash 0.9.0 覆写检查
- **规则集镜像（cfg-hub，v2026.10.17.2）**：订阅域名下 `/rp/` 定时抓取上游、按 sha256 固定已验收版本（AI / 支付列表人工放行）、上游失效自动回退；`doctor.py --rp-mirror` 监控

### 分组与平台地区
- **10 个可见分组**（₿ 加密默认关，可在 answers 打开）：见下方分组表
- **「·稳定」池**：同落地多入口 url-test 挑最快，出口 IP 不变；地区池默认 hidden
- **`platform-regions`**：按官方来源维护各平台拒服 / 当地封锁出口国（`references/platform-regions.{md,yaml}` + `platform_regions.py`）
  - AI/ChatGPT 违规出口 → FAIL；其他组 → WARN；`select_nodes.py` / `doctor.py` / cfg-hub Worker 同步检查
  - 预测市场 / 交易所 / CN 排除前端（Jupiter、GMGN、Photon 等）**只列名单、不做绕过分流**（`not_routed`，规则 10）
- 机场：`region` 前缀（HK/JP/SG/TW/US/UK/KR）；`proxy-providers` + filter，不写死节点名

### 导入与选线（S6–S7）
- Clash Verge Rev：`select_nodes.py plan|apply`（控制器 API，带地区过滤）
- FlClash：无外控，按 [flclash-selection.md](references/clients/flclash-selection.md) 点选或 computer-use
- `doctor.py`：系统代理 / 环境变量 / TUN / ChatGPT·TikTok·Netflix 出口等（Python，Windows 无需 bash）
- `chatgpt_reconnect.py`：ChatGPT 一直 reconnecting 一键排查/修复（先备份）
- `node_probe.py`、`routing_sim.py`、隔离内核匹配规则（住宅组可换成 REJECT 做只读仿真）

### 验收与环境指纹（S8）
- `acceptance.py`：对照 [IPPure](https://ippure.com/claude.html) —— Claude 三域名出口、DNS、TUN、代理环境变量 / 系统代理、`ANTHROPIC_BASE_URL`、时区/语言/字体/WebRTC、CheckCC 同口径分
- 内置检测页 `acceptance.py envcheck`：移植 **CheckCC** v1.1.1 全部信号与评分（MIT © yacuo/CheckCC；无赞助/推广链接）
- 外部交叉：ippure.com、checkcc.org（均走 🏠）
- `--fix` 逐项询问；报告写入 `reports/`（0600）
- Reality 被墙：[reality-blocked.md](references/reality-blocked.md) + `reality_check.py`（绑物理网卡）+ `rotate` + Hy2/CDN/换 IP + `xui_import.py`（3x-ui 只读）
- 可选每日体检：`healthcheck.py`（launchd / cron / 任务计划，需 `--confirm`）

### 在线订阅 cfg-hub（S9）
- Cloudflare Worker：输出与 `build_profile.py` **字节一致**（`test_parity.mjs`）；管理页编辑、版本回滚、添加机场
- `worker/deploy.py`：你自己 `wrangler login`；`plan` → 批准后 `run --confirm [--qr]`；拒绝业务域名 / workers.dev / apex
- 订阅 URL + 可选本机二维码；详见 [remote-subscription.md](references/remote-subscription.md)
- 可选说明：[edgetunnel-worker.md](references/edgetunnel-worker.md)（违反 CF 条款，仅独立小号+独立域名）

### 工程与发布
- 全套 unittest（含 regions / clients / CheckCC 对齐 / JS↔Python 校验）
- `secretscan.sh`：发布前扫描；仅允许 recommendations.yaml 内推广链接
- 仓库仅占位符；真实值永不进 git

---

## 它解决什么
- **Claude / LinkedIn / 支付** 只从你自己的**同一个美国静态住宅 IP** 出去（HK 中转服务端链 或 美国 VPS 前置链），任何可选项都不能落到别的 IP —— `check_invariants.py` 自动检查。
- **各平台的出口地区**（哪些地区 Claude / ChatGPT / TikTok 等拒绝服务或被当地封锁）见 `references/platform-regions.md`，`check_invariants.py` 自动检查；预测市场 / 交易所只列名单供参考，不做分流，请遵守平台条款和当地法律。
- **ChatGPT** 走自建美国 VPS 固定 IPv4；机场只作备用且不含香港；拒绝 QUIC，治“一直 reconnecting”。附**一键修复** `chatgpt_reconnect.py`（`.sh` 为薄包装）。
- **LinkedIn** 强制美国住宅，防止被跳到 linkedin.cn。
- **按平台服务地区分流**：TikTok 永不走香港（实测部分日本/新加坡 IP 被 TikTok 识别成巴西/阿联酋，也排除）；Netflix 默认台湾；Telegram 新加坡；Meta/X/Amazon/Spotify 固定美国一个出口；YouTube/GitHub 走亚洲最快。
- **「·稳定」分组**：同一落地机房的多个入口自动挑最快，出口 IP 不变 → 又快又不触发异地风控。
- **DNS 不泄漏**：国外域名 DoH 经美国组发出；国内 DoH 只解析 cn/private 规则集里的域名（与规则同一份 .mrs，`geodata-mode: false`）；不配 fallback。
- **默认 TUN 开、系统代理关**：配置自带 `tun:`（mixed 栈、自动路由、劫持 53 端口 DNS、strict-route）；Claude Code 等命令行**不要**导出 HTTPS_PROXY（会被 IPPure 一类检测识别），靠 TUN。
- **多端新手引导**：iPhone（Shadowrocket）/ Android / Windows / macOS / Linux / OpenWrt / 软路由 / 电视盒。
- **国内托管的 AI 一律直连（v2026.10.17.3，设计决定）**：DeepSeek（含 api.deepseek.com，OpenCode 用的国内接口）、Kimi 国内版、通义千问、豆包、智谱 bigmodel/chatglm 显式 DIRECT，排在 AI 目录之前；名单在 `references/platform-regions.yaml` 的 `china_hosted_ai`，`test_china_ai_direct.py` 防止被悄悄改成住宅。z.ai、kimi.ai 等海外版仍走 🏠 美国住宅
- **ChatGPT 不再无限重连（v2026.12.02）**：配置加 TCP 保活（`keep-alive-idle: 60`、`keep-alive-interval: 30`），长时间没数据的连接不会被中间设备悄悄掐断；`🤖 ChatGPT` 改成自动故障转移（fallback）：平时走自建 ChatGPT 节点，节点连不上时自动切到机场备用（不含香港 / 住宅 / 共享订阅），恢复后切回；永远不会落到直连或住宅组。
- **逐项排查**（Python，Windows 无需 bash）：`doctor.py` + `validate.py`（可自动下载固定版本、校验 SHA-256 的 mihomo 测试内核）+ [排查清单](references/troubleshooting.md)。

## 安装 & 让 Agent 带你走（推荐）
下载页：**https://ipythoning.github.io/goglobal-infra/downloads/**（中文说明、版本与 SHA-256 清单；由 GitHub Pages 托管，不再维护独立站点副本）

macOS / Linux：
```sh
curl -fsSL https://ipythoning.github.io/goglobal-infra/downloads/install.sh | sh
# 指定装给谁：| sh -s -- --agent claude（Claude Code）| agents（Codex / Cursor / OpenCode / Copilot，~/.agents/skills/）| all
```
Windows PowerShell：
```powershell
irm https://ipythoning.github.io/goglobal-infra/downloads/install.ps1 | iex
```
脚本只做「下载 → 校验 SHA-256 → 解压 → 复制 Skill 文件夹」，旧版移到 `~/.config/goglobal-proxy/skill-backups/`，不运行包里的其他东西。离线安装、固定版本见 [references/install.md](references/install.md)。

GitHub 恢复后可选（`skills` 安装器）：
```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
# Codex / Cursor / OpenCode / Copilot 用 --agent codex|cursor|opencode|github-copilot（都装到 ~/.agents/skills/）
```
PowerShell、各 Agent 的安装目录与调用方式、国内无法访问 GitHub/npm 时的起步办法（先买临时机场、npmmirror、离线包）见 [references/install.md](references/install.md)。
然后对 Agent 说：“用 goglobal-proxy-routing 带我从零配置”。它会按 **S0–S9** 一步一问（进度存 `~/.config/goglobal-proxy/state.json`，换 Agent 也能接着走）：
S0 国内起步 → S1 客户端（[各系统图文指南](references/clients/README.md)：macOS / Windows / Android 用 FlClash 或 Clash Verge Rev，iOS 主推 Shadowrocket，免费可用 Clash Mi；OpenWrt/软路由用 OpenClash；电视盒优先网关） → S2 缺什么用推荐链接买 → S3 VPS 密钥/身份/只读检查 → S4 你批准后部署 → S5 生成配置 → S6 导入选线（Clash Verge Rev 可用 `select_nodes.py` 通过控制接口自动选；FlClash 按清单点选） → S7 自动检查 → S8 IPPure / CheckCC 验收 → S9 可选在线订阅。
- 机密默认**严格模式**：只在你自己终端的隐藏输入或本地私有文件里填写，Agent 看不到；也可选“粘贴到聊天”（会先提示风险）。
- 所有私有文件在 `~/.config/goglobal-proxy/`（answers.yaml、values.env、vps/、keys/、reports/…，仅本人可读），绝不进本目录或 git。

## 验收（S8，`scripts/acceptance.py`）
- `acceptance.py`：只读检查。内容包括：
  - Claude 三个域名的出口是否等于住宅 IP；
  - DNS 泄漏、TUN；
  - 代理环境变量 / 系统代理、`ANTHROPIC_BASE_URL` 中转；
  - 时区 / TZ（Asia/Shanghai 等 → 建议 Asia/Singapore）、语言、浏览器语言、字体、WebRTC；
  - CheckCC 同口径评分 + 一致性。

  报告写到 `~/.config/goglobal-proxy/reports/`。`--fix` 每项先问再改。
- `acceptance.py envcheck`：在 127.0.0.1 打开内置检测页（移植 [CheckCC](https://github.com/yacuo/check-cc) v1.1.1 全部信号与评分，MIT © yacuo/CheckCC），结果自动写回报告。
- 外部交叉验证：https://ippure.com/claude.html（最终标准）与 https://checkcc.org。两个站点都走 🏠 美国住宅。
- 国内连不上 Reality：参见 [reality-blocked.md](references/reality-blocked.md)，涉及 `reality_check.py`（绑定物理网卡）、`vps_wizard.py rotate`、Hysteria2、CDN、换 IP，以及 3x-ui 只读导入 `xui_import.py`。
- 可选每日体检：`healthcheck.py`（launchd / cron / 任务计划，需显式安装）。在线订阅一键部署：`worker/deploy.py`（你自己 `wrangler login`）。

## 自建 VPS（可选，`scripts/vps_wizard.py`）
角色：`residential_relay`（VPS 所有流量转给住宅 SOCKS5，出口=住宅 IP）/ `chatgpt`（固定 IP 直出的 Reality 专线）/ `both`。可选 Hysteria2 备用入站。
`keygen → template/intake → copy-id（只有密码时）→ identity → check（只读）→ deploy（先列出改动，--confirm 才执行）→ apply（SSH 读回参数 → values.env/answers → 生成 → 检查 → mihomo -t）`。
支持 Debian 12/13、Ubuntu 22.04/24.04；发现已有 3x-ui/xray 默认拒绝部署；不开 HTTP 订阅端口。部分代码改编自 CCBaga（MIT，见 [THIRD_PARTY](THIRD_PARTY/README.md)）。

## 快速开始（只用向导）
```sh
python3 -m pip install pyyaml
python3 scripts/setup_wizard.py            # 先选套餐：1 只有机场 / 2 机场+美国静态住宅 IP / 3 机场+VPS+住宅IP 完整版 / 4 自定义；国家用中文选；机密隐藏输入
# 生成 ~/.config/goglobal-proxy/answers.yaml（非机密）+ values.env（机密, 600）+ profile.<时间>.yaml，并自动跑 check_invariants
python3 scripts/validate.py ~/.config/goglobal-proxy/profile.<时间>.yaml ~/.config/goglobal-proxy/values.env --fetch-core   # 无内核时自动下载并校验
# 导入客户端；向导最后会只列出这份配置里真正有的分组该怎么选
```
手动方式：复制 `templates/answers.example.yaml` 和 `templates/values.example.env`，然后
`python3 scripts/build_profile.py answers.yaml --values values.env -o profile.yaml`。

## 分组（默认，全部可在 answers.yaml 改名/改出口/开关模块）
| 组 | 走什么 | 默认 |
|---|---|---|
| 🚀 默认代理 | 漏网之鱼、一般国外网站、微软/Bing | ♻️ 自动·亚洲 |
| 🏠 美国住宅 | 所有 AI + 依赖域名（含 Bedrock / Azure OpenAI / Vertex AI）、LinkedIn、支付、IP 检测、国外 DNS | 只有落地同一住宅 IP 的线路 |
| 🤖 ChatGPT | OpenAI | 自建 VPS（机场备用隐藏、无香港） |
| 🔍 Google | Google 全家桶（不含 YouTube） | 🏠 美国住宅 |
| 🌐 社媒电商 | X / Meta（含 WhatsApp）/ TikTok / Amazon / Shopify / eBay / Etsy / Pinterest / Snapchat | 🇺🇸 美国·稳定（无香港/误判出口） |
| 📺 国外媒体 | YouTube / Netflix / Disney+ / Twitch | 🇹🇼 台湾·稳定 |
| ✈️ 通讯 | Telegram / Discord / Signal / Line | 🇸🇬 新加坡·稳定 |
| 🛠️ 开发者 | GitHub / GitLab / Docker / npm / PyPI / crates / Go / 托管 / 云控制台 | ♻️ 自动·亚洲 |
| ₿ 加密（可选，默认关） | 非托管链上工具：钱包 / RPC / 浏览器 / 行情 / 部分 DEX。**交易所、Polymarket、Jupiter / GMGN / Photon 不在内** | 🇯🇵 日本·稳定（不放香港/大陆/美国/英国） |
| 🔧 手动选节点 | 全部节点 | — |

订阅节点名没写地区时，在 `airports[].region` 指定（HK/JP/SG/TW/US/UK/KR）；免费/公共订阅加 `shared: true`，永不用于 ChatGPT 备用。Spotify、Hulu/HBO 等直接钉在 🇺🇸 美国·稳定 池；地区池 `hidden: true` 不显示。模块在 `modules/`（插件式，可增删）。

### 与实测配置的差异（2026-12，更新至 2026-12-16）

上表是**严格住宅模型**：AI 账号组只放落地同一住宅 IP 的线路，机场一律不进。
实际在用的配置是**可用性优先模型**，主要差异：

1. AI 拆成 `🤖 Claude` / `✨ Gemini` / `💬 ChatGPT` **三个独立 select**，某一平台出问题只换这一组；
2. 选项顺序是**住宅三路径 + 自建中转兜底在前、机场候选在后**（AI 组用 `use` 挂 5 家 provider 作未验证候选；`🏠 静态住宅` 本身不混入机场；旧的隐藏 `🛟 ChatGPT·机场备用` 已不存在）；
3. 新增 `🎬 4K流媒体` 可见组：`⚡ 4K高速自动`（隐藏 url-test 池，排除 5 家中的 1 家 provider）+ 香港 / 新加坡 / 日本 / 台湾 / 美国稳定备选，YouTube 系从 `📺 国外媒体` 移入并在规则前拦截 QUIC；
4. **支付路由拆分**：Stripe 系 → `🚀 默认代理`，hCaptcha / Turnstile / PayPal 及部分金融域名 → `🏠 静态住宅`，当前没有独立 `💳 支付验证` 组（严格模型是支付统一走住宅；该拆分不满足同组同出口要求，见基线 §5）；
5. 额外保留 `📋 全部节点（未验证候选）` 组，只用于手工排查，不参与任何规则；
6. DNS 实际值由 FlClash 全局覆写把国外 DoH 指向 `#🚀 默认代理`；profile 内仍写 `#🏠 静态住宅`，这是建议修正的不一致（否则换客户端或关闭覆写后 DNS 会绑回住宅组，住宅组不可达时可能重演断网）。

完整组表、选项顺序、规则顺序、DNS 与验收清单见 [references/live-baseline-2026-12.md](references/live-baseline-2026-12.md)。
选哪种取决于目标：账号安全优先 → 严格模型；"先跑通再优化" → 实测模型。**两者都不承诺解锁或零封号。**

## 还没有机场 / VPS / 住宅 IP？
向导会在缺什么时展示推荐、**购买步骤清单**，并（经你同意后）打开推荐链接：`python3 scripts/setup_wizard.py --recommend no_airport|no_residential|no_vps`。
链接在 [references/recommendations.yaml](references/recommendations.yaml)，**是作者的推广链接**，可自行判断。注意：Webshare 免费套餐是 10 个共享**机房** IP（每月 1 GB），不是住宅，不要用于 AI；住宅请买付费 Static Residential。

## 重要提醒
- 这些设置降低“网络环境”类风险，**不保证不封号**；账号资格以各平台政策为准（如 Anthropic 支持地区）。
- 机场节点名里的“住宅/家宽”不等于真正的住宅 IP。
- 在线订阅：`worker/` 是一个只下发配置的 Cloudflare Worker（cfg-hub），输出与 build_profile.py 完全一致，可在线编辑、版本回滚，见 [remote-subscription.md](references/remote-subscription.md)。
- 可选的 Cloudflare Worker（edgetunnel）线路违反 CF 条款，只能用独立小号和独立域名，见 [edgetunnel-worker.md](references/edgetunnel-worker.md)。

---

## English (brief)
An installable agent Skill that renders a complete mihomo profile from a placeholder template plus a private `values.env`: Claude/LinkedIn/payments pinned to one US static-residential IP (statically enforced), ChatGPT on a fixed US VPS with QUIC blocked, LinkedIn forced to the US exit, region-aware platform groups (TikTok never via HK; same-exit "stable" groups pick the fastest entry while keeping one exit IP), leak-free DNS, a one-click ChatGPT reconnect fixer and a doctor for item-by-item troubleshooting (all checks are Python, so Windows needs no bash; validate can fetch a pinned, SHA-256-verified mihomo test core). Profiles ship TUN on / system proxy off; CLIs such as Claude Code should rely on TUN instead of proxy environment variables. Install: `curl -fsSL https://ipythoning.github.io/goglobal-infra/downloads/install.sh | sh` (Windows: `irm https://ipythoning.github.io/goglobal-infra/downloads/install.ps1 | iex`; files https://ipythoning.github.io/goglobal-infra/downloads/); or `npx skills add … --agent <id>` (see references/install.md); per-OS client guides in references/clients/; plain-language wizard presets; controller-based node selection for Clash Verge Rev. Start with `SKILL.md`: a staged, resumable S0–S9 flow (state in `~/.config/goglobal-proxy/`), strict secret handling by default, optional own-VPS deploy (`vps_wizard.py`, read-only check + explicit approval) and an acceptance stage (`acceptance.py`: scripted IPPure checks plus a bundled local check page porting all CheckCC v1.1.1 signals, MIT © yacuo/CheckCC; ippure.com and checkcc.org as external cross-checks). Also: Reality-blocked runbook (`reality_check.py`, `vps_wizard.py rotate`, read-only `xui_import.py`), opt-in `healthcheck.py`, and `worker/deploy.py` for cfg-hub. Also: a default-on **direct-apps** module (remote desktop / mesh VPN / meeting apps go DIRECT by process name and CN service domain, placed after every AI/residential rule), optional **₿ crypto** group for non-custodial tooling, **platform-regions** allow/deny checks, and multi-platform beginner guides (Shadowrocket on iOS; FlClash on desktop/Android; OpenClash on OpenWrt/soft router; TV via gateway or FlClash). See **完整特性列表** above for the full checklist. No account-safety guarantee.
