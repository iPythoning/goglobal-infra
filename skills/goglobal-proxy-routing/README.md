# goglobal-proxy-routing · AI 分流 + 按平台地区分流（mihomo / FlClash / Clash Verge Rev）

> 一份可安装的 Skill：任何能在你电脑上跑命令的 Agent 都能用它生成、校验、安装并逐项排查一整套代理分流配置。仓库里只有占位符，你的 IP、账号、密码、订阅链接只放在本地 `values.env`。

## 它解决什么
- **Claude / LinkedIn / 支付** 只从你自己的**同一个美国静态住宅 IP** 出去（HK 中转服务端链 或 美国 VPS 前置链），任何可选项都不能落到别的 IP —— `check_invariants.py` 自动检查。
- **ChatGPT** 走自建美国 VPS 固定 IPv4；机场只作备用且不含香港；拒绝 QUIC，治“一直 reconnecting”。附**一键修复** `chatgpt_reconnect.sh`。
- **LinkedIn** 强制美国住宅，防止被跳到 linkedin.cn。
- **按平台服务地区分流**：TikTok 永不走香港（实测部分日本/新加坡 IP 被 TikTok 识别成巴西/阿联酋，也排除）；Netflix 默认台湾；Telegram 新加坡；Meta/X/Amazon/Spotify 固定美国一个出口；YouTube/GitHub 走亚洲最快。
- **「·稳定」分组**：同一落地机房的多个入口自动挑最快，出口 IP 不变 → 又快又不触发异地风控。
- **DNS 不泄漏**：国外域名 DoH 经美国组发出；国内 DoH 只解析 geosite:cn；不配 fallback。
- **逐项排查**：`doctor.sh` + [排查清单](references/troubleshooting.md)。

## 快速开始（交互式）
```sh
python3 -m pip install pyyaml
python3 scripts/setup_wizard.py            # 逐步问答：机场 → 自建节点(协议) → 住宅出口 → 各类出口国家 → 模块；机密隐藏输入
# 生成 ~/.config/goglobal-proxy/answers.yaml（非机密）+ values.env（机密, 600）+ profile.<时间>.yaml，并自动跑 check_invariants
bash scripts/validate.sh ~/.config/goglobal-proxy/profile.*.yaml ~/.config/goglobal-proxy/values.env /path/to/mihomo   # go1.26 构建
# 备份当前配置后替换，然后在 FlClash 里重新选中该配置（FlClash 不能被外部重载）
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
Spotify、Hulu/HBO 等直接钉在 🇺🇸 美国·稳定 池；地区池 `hidden: true` 不显示。模块在 `modules/`（插件式，可增删）。

## 还没有机场 / VPS / 住宅 IP？
向导会在缺什么时展示并（经你同意后）打开推荐链接：`python3 scripts/setup_wizard.py --recommend no_airport|no_residential|no_vps`。
链接在 [references/recommendations.yaml](references/recommendations.yaml)，**是作者的推广链接**，可自行判断。

## 重要提醒
- 这些设置降低“网络环境”类风险，**不保证不封号**；账号资格以各平台政策为准（如 Anthropic 支持地区）。
- 机场节点名里的“住宅/家宽”不等于真正的住宅 IP。
- 在线订阅：`worker/` 是一个只下发配置的 Cloudflare Worker（cfg-hub），输出与 build_profile.py 完全一致，可在线编辑、版本回滚，见 [remote-subscription.md](references/remote-subscription.md)。
- 可选的 Cloudflare Worker（edgetunnel）线路违反 CF 条款，只能用独立小号和独立域名，见 [edgetunnel-worker.md](references/edgetunnel-worker.md)。

---

## English (brief)
An installable agent Skill that renders a complete mihomo profile from a placeholder template plus a private `values.env`: Claude/LinkedIn/payments pinned to one US static-residential IP (statically enforced), ChatGPT on a fixed US VPS with QUIC blocked, LinkedIn forced to the US exit, region-aware platform groups (TikTok never via HK; same-exit "stable" groups pick the fastest entry while keeping one exit IP), leak-free DNS, a one-click ChatGPT reconnect fixer and a doctor script for item-by-item troubleshooting. Start with `SKILL.md`. No account-safety guarantee.
