# 软路由（iStoreOS / ImmortalWrt / 旁路由）：OpenClash 或 homeproxy

软路由 = 一台小电脑 / x86 盒子跑 OpenWrt 系固件，当网关或旁路由。目标与 [openwrt.md](openwrt.md) 相同：全家设备自动分流。

## 怎么选客户端插件

| 插件 | 内核 | 与 cfg-hub YAML | 说明 |
|---|---|---|---|
| **OpenClash**（主推） | Mihomo | **直接导入** | 与手机/电脑 FlClash 同一配置思路。官方 <https://github.com/vernesong/OpenClash> |
| **homeproxy**（备选） | sing-box | 需确认对 Clash 订阅的兼容或转换 | ImmortalWrt 常用。官方 <https://github.com/immortalwrt/homeproxy> |

新手有 cfg-hub Clash Meta 订阅时：**优先 OpenClash**，少踩格式坑。

## iStoreOS / ImmortalWrt 上装 OpenClash（真人）

1. 浏览器打开软路由管理页（地址见贴纸 / 说明书，一般为局域网网关）。
2. **软件包** 中搜索 `luci-app-openclash`；若没有，从 OpenClash Releases 上传 ipk/apk。
3. 装好后：**服务 → OpenClash** → 添加 cfg-hub 订阅 URL → 更新 → 启用 → 启动。
4. 运行模式、TUN/转发按 OpenClash 新手向导勾选；保存并应用。

## 主路由 vs 旁路由（概念）

- **主路由：** 光猫桥接 → 软路由拨号/接 WAN；家里 DHCP 网关 = 软路由。最省心。
- **旁路由：** 主路由仍上网；软路由只接 LAN，设备把**网关**改成软路由 IP（或主路由里把 DHCP 网关指过去）。适合不敢改光猫时。

改网关属于你家网络操作，Agent 只给清单，由你确认后再改。

## homeproxy 备选（ImmortalWrt）

1. 软件包安装 `luci-app-homeproxy`（依赖 sing-box 等，见上游 README）。
2. **服务 → HomeProxy**：若界面支持 Clash / Meta 订阅，粘贴同一 URL；否则需按上游文档转换，**超出新手范围时改回 OpenClash**。
3. 启用并放行防火墙；用一台电脑做三步冒烟。

## 选分组与冒烟

同 [flclash-selection.md](flclash-selection.md) 与 [README.md](README.md)。电视、游戏机只需把网关指到软路由，不必装 App。
