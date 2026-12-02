# 各端客户端引导（S1）

小白按「你有哪台设备」选一份指南。目标：用**最简单、尽量免费**的客户端，导入 cfg-hub 的 **Clash Meta / mihomo YAML** 订阅，打开 TUN（或系统 VPN），选好分组，做 3 步冒烟。

| 设备 | 主推客户端 | 价格 | 指南 |
|---|---|---|---|
| **iPhone / iPad** | Shadowrocket（扫码/粘贴） | 约 $2.99 一次性 | [ios.md](ios.md) |
| 同上（免费备选） | Clash Mi（完整 mihomo） / Streisand | 免费 | [ios.md](ios.md) |
| **Android 手机** | FlClash | 免费开源 | [android.md](android.md) |
| **Windows 10/11** | FlClash（或 Clash Verge Rev） | 免费 | [windows.md](windows.md) |
| **macOS** | FlClash（或 Clash Verge Rev） | 免费 | [macos.md](macos.md) |
| **Linux 桌面** | FlClash AppImage（或 Clash Verge Rev） | 免费 | [linux.md](linux.md) |
| **OpenWrt 路由器** | OpenClash（LuCI） | 免费 | [openwrt.md](openwrt.md) |
| **软路由**（iStoreOS / ImmortalWrt 等） | OpenClash；备选 homeproxy | 免费 | [soft-router.md](soft-router.md) |
| **电视盒 / Android TV** | 盒子装 FlClash；或整网走软路由网关 | 免费 | [tv.md](tv.md) |

导入后节点选择：[flclash-selection.md](flclash-selection.md)。桌面客户端路径与内核细节：[../clients.md](../clients.md)。

## 默认策略（所有端通用）

- **TUN / VPN 开**，**系统代理关**，模式选 **Rule / 规则**。
- TUN 才能让 Claude Code、git、App 等不认系统代理的程序也走分流，并劫持 DNS，避免泄漏。
- 不要同时开两个客户端的 TUN。
- **不需要越狱 / Root。**

## 可见分组（导入后应能看到）

完整版约 10 个：`🚀 默认代理`、`🏠 美国住宅`、`🤖 ChatGPT`、`🔍 Google`、`🌐 社媒电商`、`📺 国外媒体`、`✈️ 通讯`、`🛠️ 开发者`、`₿ 加密`（可选模块）、`🔧 手动选节点`。

| 用途 | 分组 |
|---|---|
| Claude / 所有 AI / 支付 / LinkedIn | **🏠 美国住宅**（必须是住宅线，不是机场） |
| ChatGPT | **🤖 ChatGPT**（自建 VPS） |
| 钱包 / RPC / 浏览器 / 行情等链上工具 | **₿ 加密**（默认日本稳定；不要香港） |
| 其余外网 | **🚀 默认代理** 等 |

## 官方下载（务必认准）

- FlClash：<https://github.com/chen08209/FlClash/releases>（有 `SHA256SUMS`）· 站点 <https://chen08209.github.io/FlClash/>
- Clash Verge Rev：<https://github.com/clash-verge-rev/clash-verge-rev/releases>
- OpenClash：<https://github.com/vernesong/OpenClash>
- homeproxy：<https://github.com/immortalwrt/homeproxy>
- Shadowrocket（美区 App Store）：<https://apps.apple.com/us/app/shadowrocket/id932747118>
- Clash Mi（免费 mihomo）：<https://apps.apple.com/us/app/clash-mi/id6744321968>
- Streisand（免费 sing-box）：<https://apps.apple.com/us/app/streisand/id6450534064>
- Stash（付费）：<https://apps.apple.com/us/app/stash-rule-based-proxy/id1596063349>

大陆访问 GitHub 慢时，可用社区加速前缀（如 `https://ghfast.top/https://github.com/...`），**下载后必须对照发布页 SHA256**。不要用网盘「破解版」。

## cfg-hub 订阅与二维码（核实 2026-10-17）

- 订阅地址形如：`https://cfg.example.net/sub/<long-random-token>`，在管理员后台或私有凭证文件里复制。
- **管理页目前没有内置订阅二维码**（只提供链接）。部署时若用过 `deploy.py run … --qr`，终端会打出订阅 URL 的文字二维码。
- **Shadowrocket 可以扫码**：二维码内容 = 上述完整 HTTPS 订阅 URL。
- 生成二维码时：**不要把订阅 URL 粘到陌生在线「网址转二维码」网站**（等于泄露凭证）。本机用 `python3 -c` + `qrcode` 库、或电脑屏幕显示 `deploy.py --qr` 的输出，再用手机扫。
- 不会扫或没有二维码时：在 Shadowrocket 里 **粘贴 URL** 同样可靠（推荐备选）。

## 三步冒烟（每台设备导入后都做）

1. 浏览器打开 `https://www.cloudflare.com/cdn-cgi/trace`，看 `loc=` **不是** `CN`。
2. 打开 `https://ippure.com/claude.html` 或 `https://ipinfo.io`：Claude / AI 相关出口应等于你的**美国住宅 IP**（与 `RESIDENTIAL_EXIT_IP` 一致）。
3. 在代理页确认：`🏠 美国住宅` 已选住宅线；若启用了加密模块，`₿ 加密` 不要选香港。

## Agent 行为

- 装 App、输管理员/VPN 密码、点「允许」= **真人步骤**。给清单 →「做好了告诉我」→ 等。
- 有 computer-use 时，可在用户装好后点客户端界面；标签略有出入时按含义匹配。
- S1 完成后：`python3 scripts/state.py set S1 verified --note "<客户端> <版本>, TUN on"`。
