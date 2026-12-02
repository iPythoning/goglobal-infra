# S6 节点选择（导入后）

向导 / `vps_wizard.py apply` 会打印「导入后重新选中：…」。可见分组完整版约 10 个（含可选 **₿ 加密**）。

## Clash Verge Rev / 带控制器的 mihomo：脚本

- Verge 默认控制器 `http://127.0.0.1:9097`，密钥在 **设置 → Clash 设置 → External Controller**。
- 用户本地提供密钥，Agent 不必看见：

```sh
python3 scripts/select_nodes.py plan  --controller http://127.0.0.1:9097
CONTROLLER_SECRET=… python3 scripts/select_nodes.py apply --controller http://127.0.0.1:9097
```

- `apply` 会 `PUT /proxies/<组>` 并用 GET 校验。选择会持久化（`profile.store-selected: true`）。

## FlClash / 手机 / 路由：点选清单

标签因版本略有出入，按含义操作。

1. 打开 **代理 / Proxies**，顶部模式 = **规则 / Rule**。
2. **🏠 美国住宅** → 选向导写明的住宅线（`🏠 住宅·经…` 或 `🏠 <名>·住宅中转`）。**不要**选机场节点。
3. **🤖 ChatGPT**（若有）→ 选 `🇺🇸 <名>·ChatGPT`。
4. 若启用了加密模块：**₿ 加密** → 默认 **🇯🇵 日本·稳定**（或向导指定）；**不要香港 / 大陆**。
5. 其余组可保持默认；隐藏的地区池不显示是正常的。
6. 告诉 Agent「选好了」。

**computer-use：** 在代理页点开各组卡片，确认当前值高亮；不要动 TUN / 系统代理 / 配置切换。

## iOS（Shadowrocket 等）注意

非 mihomo 内核时，策略组名称可能显示不全或链式失效。以冒烟结果为准：Claude 出口必须 = 住宅 IP；不对就改用 **Clash Mi** 或检查订阅是否为 Clash Meta YAML。

## 校验（Agent）

- `python3 scripts/doctor.py --include-residential`（需同意：会经住宅发一请求）：
  - 住宅出口 = `RESIDENTIAL_EXIT_IP`；
  - ChatGPT 出口 = `CHATGPT_EXPECTED_IP`。
- FlClash 运行时配置（macOS：`~/Library/Application Support/com.follow.clash/config.yaml`）可用 `doctor.py --client-config` 确认已切换到新配置。
- **FlClash 0.9.0+ 覆写检查**：0.9.0 去掉了「按配置覆写 DNS/NTP」开关，**覆写**里勾选的键对所有订阅生效，会盖掉订阅里的 DNS 分流 / 嗅探 / TUN。
  打开 **覆写**，确认 DNS、NTP、嗅探、TUN 没有被勾选覆盖（除非你明确需要）；**覆写 → 基础 → 查找进程 = 开**（direct-apps 的 PROCESS-NAME 规则要用）。
  Agent 校验（只读，只报键名，不打印值）：
  `python3 scripts/doctor.py --profile <订阅 YAML> --client-config ~/Library/Application\ Support/com.follow.clash/config.yaml`
  → `client overrides profile keys: dns.nameserver …` 即被覆写。
