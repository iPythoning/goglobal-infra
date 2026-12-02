# iPhone / iPad：Shadowrocket（主推）与免费备选

iOS **没有** FlClash。国区 App Store 通常搜不到代理客户端，需要**非中国大陆区** Apple ID（美区 / 港区 / 日区等）。

## 选哪个？

| App | 价格 | 内核 | 适合本订阅？ | 官方 |
|---|---|---|---|---|
| **Shadowrocket（小火箭）** | 约 **$2.99** 一次性 | 自研 | **主推**：扫码/粘贴最快；Clash YAML 可导入，但链式 `dialer-proxy` 等需用冒烟验证出口 | [App Store](https://apps.apple.com/us/app/shadowrocket/id932747118) |
| **Clash Mi** | **免费** | **mihomo** | **完整兼容首选**：与电脑 FlClash 同一内核，10 个分组/规则/`dialer-proxy` 最省心 | [App Store](https://apps.apple.com/us/app/clash-mi/id6744321968) · [站点](https://clashmi.app/) |
| **Streisand** | **免费** | sing-box | 免费备选；支持 Clash YAML，规则体验可能与 mihomo 略有差异 | [App Store](https://apps.apple.com/us/app/streisand/id6450534064) |
| **Stash** | 约 $3.99–$5.99 | 自研 Clash 兼容 | 付费、界面接近 Clash；部分 mihomo 字段可能被忽略 | [App Store](https://apps.apple.com/us/app/stash-rule-based-proxy/id1596063349) |

**建议：** 愿花约 3 美元、要扫码 → Shadowrocket。一分钱不想花、要和电脑完全一致 → Clash Mi。Streisand 仍可在美区免费下载（2026-10-17 核实；国区/俄区不可用）。

## Apple ID（真人）

1. 准备一个**只用于下载**的非国区 Apple ID；在「App Store → 账户 → 媒体与购买项目」登录，**不要**登录到 iCloud。
2. **不要用网上共享 Apple ID**（有锁机风险）。
3. 付费 App 需要该区支付方式（正规礼品卡即可）。

## Shadowrocket：安装与导入

### 安装
1. 用非国区 ID 打开 App Store，搜索 **Shadowrocket**，开发者 **Shadow Launch Technology Limited**，约 $2.99，安装。
2. 装好后可切回自己的 Apple ID（媒体与购买）。

### 方法 A — 粘贴订阅 URL（最稳）
1. 在电脑打开 cfg-hub **管理页**或私有凭证，复制 `https://cfg.example.net/sub/<long-random-token>`（完整一行）。
2. 手机 Shadowrocket → 右上角 **+** → 类型选 **Subscribe（订阅）** → URL 粘贴 → 起名如 `CF自建` → 完成。
3. 回首页下拉或点更新，等节点出现。

### 方法 B — 扫二维码
1. Shadowrocket **支持扫码**：首页左上角扫码，或 **+** → 扫码；内容须是**完整 HTTPS 订阅 URL**。
2. cfg-hub **管理页目前没有内置二维码**。请用下面之一在本机生成后，用手机扫：
   - 部署时终端里的 `deploy.py … --qr` 文字码；
   - 本机：`python3 -m pip install qrcode` 后，用私有环境里的 `SUB_URL` 生成（**不要把 URL 交给陌生在线转码站**）。
3. 扫完核对识别出的域名是你的中立域名，再确认导入。

### 连接（= iOS 的 TUN）
1. 选一个节点或让策略组生效后，打开顶部连接开关。
2. 系统弹出 **添加 VPN 配置** → **允许** → Face ID / 密码。
3. 状态栏出现 VPN 标志。使用 **规则 / Config** 模式，不要全局乱指一个机场节点代替住宅组。

### 分组提醒
- Claude / AI → 代理页里找到 **🏠 美国住宅**（或等价名），确认是住宅线。
- 链上工具 → **₿ 加密**（不要香港）。
- 非 mihomo 内核时，**务必做三步冒烟**（见 [README.md](README.md)），确认出口 IP 正确。

## Clash Mi（免费完整兼容）简要

1. App Store 装 [Clash Mi](https://apps.apple.com/us/app/clash-mi/id6744321968)。
2. 添加配置 → URL → 粘贴 cfg-hub `/sub/…`。
3. 允许 VPN；模式 Rule；按 [flclash-selection.md](flclash-selection.md) 选组。

## Streisand（免费备选）简要

1. 装 [Streisand](https://apps.apple.com/us/app/streisand/id6450534064)。
2. 配置 → 从 URL 导入 → 粘贴订阅（支持 Clash YAML）。
3. 连接并允许 VPN；完成后做冒烟，确认 AI 出口仍是住宅 IP。

## 做好后

告诉 Agent：「iOS Shadowrocket / Clash Mi 已导入，VPN 已开」。Agent 记：`state.py set S1 verified --note "iOS <app>, VPN on"`。

## 远程桌面 / 会议 App 连不上

iOS 不允许 VPN 类 App 识别是哪个 App 发出的连接，订阅里的 `direct-apps` 进程规则（UU远程、向日葵、ToDesk…）**在 iPhone 上不生效**，只有其中的国内域名直连部分有效。若远程 / 会议 App 仍连不上：App 内代理设为「不使用代理」，必要时用时暂停 VPN。详见 [troubleshooting.md §21](../troubleshooting.md)。
