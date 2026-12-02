# 电视盒 / Android TV / Apple TV

电视浏览器难折腾时，优先让电视**走路由器网关**；盒子能装 APK 再考虑本地客户端。

## 方案 A（最简单）：路由器 / 软路由网关

1. 先按 [openwrt.md](openwrt.md) 或 [soft-router.md](soft-router.md) 配好 OpenClash。
2. 电视 / 盒子网络设置：
   - IP：DHCP 或手动；
   - **网关** = 跑 OpenClash 的路由 IP；
   - DNS 可填路由 IP 或公共 DNS（分流由路由劫持时，填路由即可）。
3. 电视上不要再开 VPN App。
4. 用电视自带浏览器或手机热点对比：在同一 Wi-Fi 下打开 trace，确认 `loc≠CN`。

适合：小米盒子、当贝、多数 Android TV、智能电视局域网播放。

## 方案 B：Android 电视盒直接装 FlClash

1. 确认盒子是 Android / Android TV，并允许「未知来源」。
2. 用 U 盘或下载器安装 FlClash 的 **`android-arm64-v8a` APK**（官方 <https://github.com/chen08209/FlClash/releases>）。部分 `armeabi-v7a` 老盒子选 v7a 包。
3. 导入 cfg-hub URL（可用手机浏览器下载 yaml 再拷贝，或盒子浏览器粘贴 URL）。
4. 允许 VPN；模式规则；选组见 [flclash-selection.md](flclash-selection.md)。
5. 遥控器难操作时：用「发送文件」或 ADB 仅作传文件（**不要求 Root**）。

## 方案 C：Apple TV

- Shadowrocket / Stash 的 App Store 页面标注支持 Apple TV（tvOS）时，可用同一非国区 Apple ID 安装，并粘贴订阅 URL。
- 若商店不可用或操作困难：**改用方案 A（网关）**，Apple TV 只当普通局域网设备。

## 不要做的事

- 不要为看电视去越狱 / 刷来路不明的「破解 VPN 固件」。
- 不要把订阅二维码拍到公开社交平台。

## 冒烟

在电视浏览器（或同网关的手机）做 [README.md](README.md) 三步。流媒体分组走 **📺 国外媒体**；与 Claude 无关，不必强行选住宅组。
