# Windows 10/11：FlClash（主推）或 Clash Verge Rev

## 下载哪个文件

- FlClash：<https://github.com/chen08209/FlClash/releases>
  - 常见 PC：`FlClash-<ver>-windows-amd64-setup.exe`
  - ARM（Surface / 骁龙本）：`…-arm64-setup.exe`
- Verge：<https://github.com/clash-verge-rev/clash-verge-rev/releases>  
  `Clash.Verge_<ver>_x64-setup.exe`；仅当缺 WebView2 时用 `fixed_webview2` 包。
- 校验（PowerShell）：`certutil -hashfile $env:USERPROFILE\Downloads\FlClash-*-setup.exe SHA256`

## 安装（真人）

1. 运行安装包。SmartScreen「已保护你的电脑」→ **更多信息** → **仍要运行**（仅限你校验过的文件）。
2. UAC「是否允许此应用更改」→ **是**。
3. 窗口出现后告诉 Agent。

## TUN 开、系统代理关

**FlClash：** 工具 → 开 **虚拟网卡 / TUN**（可能再弹 UAC）→ **系统代理关** → 模式 **规则**。

**Verge：** 先装 **服务模式**，再开 TUN，关系统代理。不装服务模式则 TUN 常失败或每次都要管理员运行。

## 注意

- 配置里 `strict-route: true` 会加防火墙规则防 DNS 绕过。若共享打印机 / 虚拟机异常，可在 answers 里设 `tun.strict_route: false` 后重建。
- 杀毒软件可能拦 wintun：对官方客户端放行。
- 无需 bash：`py -3 scripts\doctor.py --profile <profile>`。

## 导入与选组

配置 → **+** → 文件或 cfg-hub URL → 当前配置 → [flclash-selection.md](flclash-selection.md)。

## 三步冒烟

见 [README.md](README.md)。浏览器打开 trace / ippure 即可。
