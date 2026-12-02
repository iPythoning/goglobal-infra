# OpenWrt 路由器：OpenClash（新手 LuCI 路径）

把分流放在路由器上后，**手机 / 电脑 / 电视**只要连这个 Wi-Fi（或设网关），不必每台装客户端。适合「全家一起用」。

## 主推

- **OpenClash**（Mihomo / Clash Meta）：直接吃 cfg-hub 的 Clash Meta YAML。  
  官方：<https://github.com/vernesong/OpenClash>
- 不要 Root 手机；需要的是能刷 OpenWrt、且内存建议 ≥ 256MB（512MB+ 更稳）。

## 安装（真人，在 LuCI）

1. 浏览器打开路由器：路由器管理页（地址见机身贴纸 / 说明书，常见为局域网网关）→ 用管理员登录。
2. 从 OpenClash Releases 下载对应架构的 `luci-app-openclash_*.ipk`（或新版 `*.apk`）。
3. **系统 → 软件包** → 上传安装；按提示装齐依赖（常见：`bash` `curl` `ca-bundle` `ruby` `ruby-yaml` `dnsmasq-full` `kmod-tun` 等，以仓库 README 为准）。
4. 刷新页面，左侧出现 **服务 → OpenClash**。

若官方源已带 `luci-app-openclash`，也可在软件包里直接搜索安装（版本可能落后，注意内核兼容）。

## 导入订阅

1. OpenClash → **配置订阅**（或「配置文件」）→ 添加订阅。
2. 类型选 **Clash**；URL 填 cfg-hub：`https://cfg.example.net/sub/<long-random-token>`。
3. 更新订阅 → 设为启用配置。
4. **运行模式**新手选 **Fake-IP** 或文档推荐的兼容模式；开启 **流量转发 / TUN**（名称因版本而异，目标是让局域网设备经路由器分流）。
5. 启动 OpenClash；在「代理」页按电脑版同样选择 **🏠 美国住宅**、**₿ 加密** 等（见 [flclash-selection.md](flclash-selection.md)）。

## 让家里设备走路由器

1. 手机 / 电视连该路由的 Wi-Fi（或 LAN）。
2. 确认 DHCP 下发的网关 = 路由器 LAN IP。
3. 设备上**不要再开**另一个 VPN 客户端（会打架）。

## 三步冒烟（在任意一台联网设备上）

与 [README.md](README.md) 相同：trace 的 `loc≠CN`；AI 出口 = 住宅 IP；分组正确。

## 注意

- 订阅 URL 等于密码：不要发到公开论坛。
- 路由器磁盘小：GEO 与规则集会占空间；空间不足时先扩容或外置存储。
- 管理页仅建议在局域网打开；勿把 LuCI 裸奔到公网。
