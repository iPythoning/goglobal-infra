# goglobal-proxy-routing · AI 分流 + 按平台地区分流（mihomo / FlClash / Clash Verge Rev）

> 一份可安装的 Skill：任何能在你电脑上跑命令的 Agent 都能用它生成、校验、安装并逐项排查一整套代理分流配置。仓库里只有占位符，你的 IP、账号、密码、订阅链接只放在本地 `values.env`。

## 它解决什么
- **Claude / LinkedIn / 支付** 只从你自己的**同一个美国静态住宅 IP** 出去（HK 中转服务端链 或 美国 VPS 前置链），任何可选项都不能落到别的 IP —— `check_invariants.py` 自动检查。
- **各平台的出口地区**（哪些地区 Claude / ChatGPT / TikTok 等拒绝服务或被当地封锁）见 `references/platform-regions.md`，`check_invariants.py` 自动检查；预测市场 / 交易所只列名单供参考，不做分流，请遵守平台条款和当地法律。
- **ChatGPT** 走自建美国 VPS 固定 IPv4；机场只作备用且不含香港；拒绝 QUIC，治“一直 reconnecting”。附**一键修复** `chatgpt_reconnect.py`（`.sh` 为薄包装）。
- **LinkedIn** 强制美国住宅，防止被跳到 linkedin.cn。
- **按平台服务地区分流**：TikTok 永不走香港（实测部分日本/新加坡 IP 被 TikTok 识别成巴西/阿联酋，也排除）；Netflix 默认台湾；Telegram 新加坡；Meta/X/Amazon/Spotify 固定美国一个出口；YouTube/GitHub 走亚洲最快。
- **「·稳定」分组**：同一落地机房的多个入口自动挑最快，出口 IP 不变 → 又快又不触发异地风控。
- **DNS 不泄漏**：国外域名 DoH 经美国组发出；国内 DoH 只解析 geosite:cn；不配 fallback。
- **默认 TUN 开、系统代理关**：配置自带 `tun:`（mixed 栈、自动路由、劫持 53 端口 DNS、strict-route）；Claude Code 等命令行**不要**导出 HTTPS_PROXY（会被 IPPure 一类检测识别），靠 TUN。
- **逐项排查**（Python，Windows 无需 bash）：`doctor.py` + `validate.py`（可自动下载固定版本、校验 SHA-256 的 mihomo 测试内核）+ [排查清单](references/troubleshooting.md)。

## 安装 & 让 Agent 带你走（推荐）
```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
# Codex / Cursor / OpenCode / Copilot 用 --agent codex|cursor|opencode|github-copilot（都装到 ~/.agents/skills/）
```
PowerShell、各 Agent 的安装目录与调用方式、国内无法访问 GitHub/npm 时的起步办法（先买临时机场、npmmirror、离线包）见 [references/install.md](references/install.md)。
然后对 Agent 说：“用 goglobal-proxy-routing 带我从零配置”。它会按 **S0–S9** 一步一问（进度存 `~/.config/goglobal-proxy/state.json`，换 Agent 也能接着走）：
S0 国内起步 → S1 客户端（[各系统图文指南](references/clients/README.md)：macOS / Windows / Android 用 FlClash 或 Clash Verge Rev，iOS 用 Clash Mi 等） → S2 缺什么用推荐链接买 → S3 VPS 密钥/身份/只读检查 → S4 你批准后部署 → S5 生成配置 → S6 导入选线（Clash Verge Rev 可用 `select_nodes.py` 通过控制接口自动选；FlClash 按清单点选） → S7 自动检查 → S8 IPPure 验收 → S9 可选在线订阅。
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
| 🏠 美国住宅 | 所有 AI + 依赖域名、LinkedIn、支付、IP 检测、国外 DNS | 只有落地同一住宅 IP 的线路 |
| 🤖 ChatGPT | OpenAI | 自建 VPS（机场备用隐藏、无香港） |
| 🔍 Google | Google 全家桶（不含 YouTube） | 🏠 美国住宅 |
| 🌐 社媒电商 | X / Meta / TikTok / Amazon | 🇺🇸 美国·稳定（无香港/误判出口） |
| 📺 国外媒体 | YouTube / Netflix / Disney+ / Twitch | 🇹🇼 台湾·稳定 |
| ✈️ 通讯 | Telegram / Discord / Line | 🇸🇬 新加坡·稳定 |
| 🛠️ 开发者 | GitHub / Docker / npm / PyPI | ♻️ 自动·亚洲 |
| 🔧 手动选节点 | 全部节点 | — |
订阅节点名没写地区时，在 `airports[].region` 指定（HK/JP/SG/TW/US/UK/KR）；免费/公共订阅加 `shared: true`，永不用于 ChatGPT 备用。Spotify、Hulu/HBO 等直接钉在 🇺🇸 美国·稳定 池；地区池 `hidden: true` 不显示。模块在 `modules/`（插件式，可增删）。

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
An installable agent Skill that renders a complete mihomo profile from a placeholder template plus a private `values.env`: Claude/LinkedIn/payments pinned to one US static-residential IP (statically enforced), ChatGPT on a fixed US VPS with QUIC blocked, LinkedIn forced to the US exit, region-aware platform groups (TikTok never via HK; same-exit "stable" groups pick the fastest entry while keeping one exit IP), leak-free DNS, a one-click ChatGPT reconnect fixer and a doctor for item-by-item troubleshooting (all checks are Python, so Windows needs no bash; validate can fetch a pinned, SHA-256-verified mihomo test core). Profiles ship TUN on / system proxy off; CLIs such as Claude Code should rely on TUN instead of proxy environment variables. Install with `npx skills add … --agent <id>` (see references/install.md); per-OS client guides in references/clients/; plain-language wizard presets; controller-based node selection for Clash Verge Rev. Start with `SKILL.md`: a staged, resumable S0–S9 flow (state in `~/.config/goglobal-proxy/`), strict secret handling by default, optional own-VPS deploy (`vps_wizard.py`, read-only check + explicit approval) and an acceptance stage (`acceptance.py`: scripted IPPure checks plus a bundled local check page porting all CheckCC v1.1.1 signals, MIT © yacuo/CheckCC; ippure.com and checkcc.org as external cross-checks). Also: Reality-blocked runbook (`reality_check.py`, `vps_wizard.py rotate`, read-only `xui_import.py`), opt-in `healthcheck.py`, and `worker/deploy.py` for cfg-hub. No account-safety guarantee.
