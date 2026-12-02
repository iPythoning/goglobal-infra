# Linux 桌面：FlClash（主推）或 Clash Verge Rev

## 下载

- FlClash：<https://github.com/chen08209/FlClash/releases>
  - 通用：`FlClash-<ver>-linux-amd64.AppImage`（arm64 选对应 `arm64`）
  - Debian/Ubuntu：`.deb`；Fedora/RHEL：`.rpm`
- Clash Verge Rev：<https://github.com/clash-verge-rev/clash-verge-rev/releases>（`.deb` / `.rpm`）
- 对照发布页校验和；GitHub 慢时用加速并校验。

## 安装（真人）

**AppImage（最简单）**

```sh
chmod +x FlClash-*-linux-*.AppImage
./FlClash-*-linux-*.AppImage
```

**deb**

```sh
sudo apt install ./FlClash-*-linux-*.deb
```

若提示缺依赖，按包管理器提示安装后重试。Wayland / 托盘因桌面环境而异，不影响代理本身。

## TUN 开、系统代理关

**FlClash：** 工具页打开 **虚拟网卡 / TUN**；关闭 **系统代理**；模式 **规则**。首次可能要输入 sudo 密码装 helper。

**Verge：** 先装 **服务模式**，再开 **TUN**，关系统代理。

不要与 NetworkManager 里另一个 VPN 同时抢默认路由。

## 导入

配置 → **+** → URL（cfg-hub `/sub/…`）或本地文件 → 设为当前 → [flclash-selection.md](flclash-selection.md)。

## 冒烟

[README.md](README.md) 三步。另可用：

```sh
curl -s https://www.cloudflare.com/cdn-cgi/trace | grep loc=
# 不应为 loc=CN
```

## 无图形界面？

用 mihomo 二进制 + systemd，或把分流放到 [openwrt.md](openwrt.md) / [soft-router.md](soft-router.md) 网关上，桌面直连网关即可。本 Skill 新手路径以图形客户端为准。
