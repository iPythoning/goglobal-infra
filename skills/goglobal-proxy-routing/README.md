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

## 快速开始
```sh
cp templates/values.example.env ~/private/values.env && chmod 600 ~/private/values.env   # 填你自己的值
python3 -m pip install pyyaml
python3 scripts/render_profile.py templates/profile.template.yaml ~/private/values.env -o ~/private/profile.new.yaml
bash scripts/validate.sh ~/private/profile.new.yaml ~/private/values.env /path/to/mihomo   # 需 go1.26 构建的 mihomo
# 备份当前配置后替换，然后在 FlClash 里重新选中该配置（FlClash 不能被外部重载）
PROXY=http://127.0.0.1:7890 PROFILE=~/private/profile.new.yaml bash scripts/doctor.sh
```
换机场后先跑 `scripts/node_probe.py` 实测各节点出口和平台识别地区，再改 `*_STABLE_FILTER`。

## 重要提醒
- 这些设置降低“网络环境”类风险，**不保证不封号**；账号资格以各平台政策为准（如 Anthropic 支持地区）。
- 机场节点名里的“住宅/家宽”不等于真正的住宅 IP。
- 可选的 Cloudflare Worker（edgetunnel）线路违反 CF 条款，只能用独立小号和独立域名，见 [edgetunnel-worker.md](references/edgetunnel-worker.md)。

---

## English (brief)
An installable agent Skill that renders a complete mihomo profile from a placeholder template plus a private `values.env`: Claude/LinkedIn/payments pinned to one US static-residential IP (statically enforced), ChatGPT on a fixed US VPS with QUIC blocked, LinkedIn forced to the US exit, region-aware platform groups (TikTok never via HK; same-exit "stable" groups pick the fastest entry while keeping one exit IP), leak-free DNS, a one-click ChatGPT reconnect fixer and a doctor script for item-by-item troubleshooting. Start with `SKILL.md`. No account-safety guarantee.
