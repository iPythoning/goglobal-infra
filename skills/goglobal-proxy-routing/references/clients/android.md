# Android：FlClash（免费开源）

## 下载哪个文件

官方发布页：<https://github.com/chen08209/FlClash/releases>（对照 `SHA256SUMS`）。

| 设备 | 文件 |
|---|---|
| 几乎所有手机 | `FlClash-<ver>-android-arm64-v8a.apk` |
| 很老的 32 位机 | `…-armeabi-v7a.apk` |
| 模拟器 | `…-x86_64.apk` |

站点也会按设备推荐：<https://chen08209.github.io/FlClash/>。不要装来路不明的「汉化包」。

## 安装（真人）

1. 用手机浏览器打开上述 Releases，下 APK。GitHub 慢可用社区加速，**下完核对 SHA256**。
2. 打开 APK → 允许「安装未知应用」（仅本次）→ 若 Play 保护提示未知开发者，仅对官方文件选「仍要安装」。
3. 打开 FlClash，告诉 Agent「装好了」。

## 导入订阅

1. **配置 / Profiles** → **+** → **URL**，粘贴 cfg-hub：`https://cfg.example.net/sub/<long-random-token>`。  
   （Android 一般不靠扫码；把链接用私信发给自己或手动输入即可。）
2. 也可把 `profile.yaml` 经私有渠道拷到手机后「从文件导入」。不要把配置发到群聊。
3. 点选该配置为当前。

## VPN 权限（= TUN）

1. 点启动。系统弹出「是否允许 FlClash 创建 VPN 连接」→ **确定**。
2. 模式选 **规则 / Rule**。Android **没有**要关的「系统代理」开关——VPN 已接管全局。
3. 可选：设置 → 电池 → FlClash → **无限制**，防止后台被杀。

## 选分组

见 [flclash-selection.md](flclash-selection.md)：

- **🏠 美国住宅** = Claude / AI；
- **₿ 加密** = 钱包等（勿选香港）。

## 三步冒烟

见 [README.md](README.md)：`cdn-cgi/trace` 的 `loc≠CN`；ippure / ipinfo 住宅出口；分组正确。

## 备选

[Clash Meta for Android / CMA](https://github.com/MetaCubeX/ClashMetaForAndroid) 等同样可导入 mihomo YAML；新手优先 FlClash（界面更简单、与电脑一致）。

## 远程桌面 / 会议 App 连不上

订阅里的 `direct-apps` 进程规则（UU远程、向日葵、ToDesk…）**在手机上不生效**：Android 的 mihomo 只认包名，规则里写的是电脑进程名；只有其中的国内域名直连部分有效。手机上某个远程 / 会议 App 连不上时：FlClash → 访问控制，把它排除在 VPN 外；App 内若设置了代理，改为「不使用代理」。详见 [troubleshooting.md §21](../troubleshooting.md)。
