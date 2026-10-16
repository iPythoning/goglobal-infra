# GoGlobal Infra：用智能体完成出海网络配置

本仓唯一维护的 Skill 是 [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)。

面向具备本地执行权限的智能体：识别环境、核对网络资源、生成候选配置、检查规则、经授权应用，再验证实际连接。纯聊天工具只能指导，不会获得本机权限。

## 入口
- [中文操作指南](docs/tutorial.zh-CN.md)
- [English guide](docs/tutorial.en.md)
- [Skill 与全部配套文件](skills/goglobal-proxy-routing/)
- [已脱敏的历史观测](docs/network-case-history.md)
- [网络资源与服务](https://shop.paibaowork.com/products/jingtai-ip-geren)

## 新版功能
1. Claude、LinkedIn及支付配置指向同一指定美国住宅出口；ChatGPT配置指向指定美国VPS。实际出口需实测。
2. 按目标平台组织地区分组；模板默认值是示例策略，不代表平台资格。
3. 从私有值渲染完整候选配置，并执行静态规则和内核校验。
4. 提供节点探测、诊断和重连排障脚本；须先审查适配与授权，不能自动运行。

## 使用条件与验证边界
需要兼容的mihomo内核及用户已有的VPS/住宅代理/订阅资源。Skill不会购买或开通资源，也不保证固定IP、DNS隐私或账号安全。新模板的合成测试不等于真实网络验收。

当前诊断工具仍需针对实际环境审查端口隔离、配置值转义、输出脱敏与连接影响；先阅读[Skill](skills/goglobal-proxy-routing/SKILL.md)，不要盲目执行脚本。历史案例不是本版本的运行证明。

## 维护
网站元数据以site.json为准。运行 `python3 scripts/build_site.py --config site.json` 更新公开导航。
旧Skill已从当前维护树移除，历史版本仅留在Git历史。
