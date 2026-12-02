# macOS：FlClash（主推）或 Clash Verge Rev

## 下载哪个文件

- 官方：<https://github.com/chen08209/FlClash/releases>（有 `SHA256SUMS`）
- Apple 芯片（M1–M4）：`FlClash-<ver>-macos-arm64.dmg`
- Intel：`…-macos-amd64.dmg`
- 不确定：菜单 → 关于本机，或 `uname -m`（`arm64` = Apple 芯片）
- 备选 Clash Verge Rev：<https://github.com/clash-verge-rev/clash-verge-rev/releases>（`aarch64` / `x64` 的 dmg）

校验：`shasum -a 256 ~/Downloads/FlClash-*.dmg`，对照 `SHA256SUMS`。

## 安装（真人）

1. 打开 dmg，把 App 拖进 **应用程序**。
2. 若 Gatekeeper 说无法打开：系统设置 → 隐私与安全性 → **仍要打开**，用密码 / Touch ID 确认。
3. 仅当校验过哈希仍无按钮时：`xattr -dr com.apple.quarantine "/Applications/FlClash.app"`。
4. 打开窗口后告诉 Agent。

## TUN 开、系统代理关

**FlClash**

1. **工具** → 打开 **虚拟网卡 / TUN**。
2. 输入管理员密码安装 helper（正常现象，只由你输入）。
3. **系统代理** 关掉；模式选 **规则**。

**Clash Verge Rev**

1. 设置 → 系统设置 → 先装 **服务模式**（输密码）。
2. 再开 **TUN**，关系统代理。
3. 检查内核是否支持 Reality ML-KEM（Xray ≥ 26.9.8 需要）：

```sh
"/Applications/Clash Verge.app/Contents/MacOS/verge-mihomo" -v
```

需要 mihomo ≥ 1.19.9 且 go1.26+。否则见 [../clients.md](../clients.md) 换核说明。

## 导入

- FlClash：**配置** → **+** → 选本地 `~/.config/goglobal-proxy/profile.*.yaml`，或粘贴 cfg-hub URL。
- Verge：Profiles → New → Local / Remote。
- 然后做 S6：[flclash-selection.md](flclash-selection.md)（Verge 可用 `scripts/select_nodes.py`）。

## 装后检查（Agent 只读）

- `python3 scripts/doctor.py --profile <profile>`：系统代理关、无代理环境变量、直连出口在境外（说明 TUN 生效）。
- `scutil --proxy` 应见 `HTTPEnable : 0`。
- 可选：登录项里勾选开机启动。

## 三步冒烟

见 [README.md](README.md)。
