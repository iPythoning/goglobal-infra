# 各平台的出口地区表（核对日期 2026-10-16）

这张表回答一个问题：**某个分组的流量从哪个国家/地区出去，平台会拒绝服务或在当地被封？**
脚本读的是同目录下的 `platform-regions.yaml`（机器可读版），本文是给人看的说明。

- **怎么用：** 正常按向导走就行。`check_invariants.py`（`validate.py` 第一步）会自动检查每个分组能用到的节点池/节点，
  落在"要避开的地区"就提示：AI / ChatGPT 分组直接 **FAIL**，其他分组 **WARN**。`select_nodes.py plan` 会检查客户端里当前选中的节点，
  `doctor.py` 会检查 ChatGPT 和 TikTok 的实际出口地区。
- **地区是按节点名判断的**（机场自己写的"香港 / 🇯🇵 / SG01"）。平台看的是真实出口 IP，所以换机场后要用
  `node_probe.py --platform` 和 `acceptance.py` 实测。已知名不副实的节点写进 `answers.yaml` 的 `constraints.tiktok_forbidden_filters`
  （实测：日本一区被 TikTok 认成巴西，新加坡一区被认成阿联酋）。
- 名字里写了"中转 / 入口 / relay"的部分算**入口**，写了"出口 / 落地"的部分算**出口**：`🇺🇸 HK中转·美国出口` 判为美国；`CN2 GIA` 不算中国。
- **原有硬规则不变：** 所有 AI（Claude、Gemini、Claude Code…）只走美国静态住宅这一个出口；住宅 / AI / ChatGPT 分组里不放任何机场节点；
  ChatGPT 机场备用永远排除香港。本表只会在这些规则之上再加检查，不会放宽。
- 官方名单会变。下表每行都附了来源，以平台页面为准。

## 一、会影响分流的平台

| 平台 | 出口要避开的地区（平台拒绝服务） | 当地封锁 / 备注 | 推荐分组 | 来源 | 核对日期 |
|---|---|---|---|---|---|
| Claude / Anthropic（claude.ai、Claude Code、API） | 白名单制，名单外都不支持。常见：中国大陆、香港、澳门、俄罗斯、白俄罗斯、伊朗、朝鲜、古巴、叙利亚、委内瑞拉、阿富汗、缅甸、也门；乌克兰的克里米亚 / 顿涅茨克 / 赫尔松 / 卢甘斯克 / 扎波罗热 | 中亚五国**都在**支持名单里。"总部在不支持地区或被其控股的公司"也不行 | 🏠 美国住宅（严格，FAIL） | https://www.anthropic.com/supported-countries | 2026-10-16 |
| ChatGPT / OpenAI | 中国大陆、香港、澳门、俄罗斯、白俄罗斯、伊朗、朝鲜、古巴、叙利亚、委内瑞拉 | 阿富汗、缅甸、也门**在** OpenAI 名单里（和 Anthropic 不同）。乌克兰"有例外" | 🤖 ChatGPT（自建 VPS）；备用不含香港（FAIL） | https://help.openai.com/en/articles/7947663-chatgpt-supported-countries | 2026-10-16 |
| Gemini 网页版 | 中国大陆（仅 Workspace）、俄罗斯、白俄罗斯、伊朗、朝鲜、古巴、叙利亚 | **香港、澳门目前在支持名单里**。但混用出口会让 Gemini 出错，所以本 Skill 仍让它走美国住宅 | 🏠 美国住宅；🔍 Google 同身份（WARN） | https://support.google.com/gemini/answer/13575153?hl=en | 2026-10-16 |
| Meta Model API（开发者） | 阿富汗、白俄罗斯、柬埔寨、中国（含港澳）、古巴、厄立特里亚、埃塞俄比亚、海地、伊朗、伊拉克、利比亚、缅甸、尼加拉瓜、朝鲜、巴基斯坦、俄罗斯、索马里、叙利亚、乌克兰被占区、委内瑞拉、西撒哈拉 | 普通用户版 Meta AI **没有官方国家名单**，只说"尚未全面开放" | 不单独分组（走 🌐 社媒电商） | https://dev.meta.ai/legal/geographic-use-policy | 2026-10-16 |
| TikTok / CapCut | 香港、印度、中国大陆 | 印度 2020-06-29 起封禁（IT 法 69A 条），至今未解除；2020 年 7 月退出香港；大陆用抖音 | 🌐 社媒电商（固定出口，WARN + 原有 TikTok FAIL 规则） | https://techcrunch.com/2025/08/22/tiktok-denies-india-comeback-after-reports-of-website-going-live/ | 2026-10-16 |
| Facebook / Instagram / WhatsApp | — | 中国大陆、俄罗斯（FB/IG 2022 年起，WhatsApp 2026 年 2 月起）、伊朗当地封锁 → 出口别选这些地区 | 🌐 社媒电商（WARN） | https://www.reuters.com/technology/russia-blocks-metas-whatsapp-messaging-service-ft-reports-2026-02-12/ | 2026-10-16 |
| X（Twitter） | — | 中国大陆、伊朗、俄罗斯（2022-03-04 起）当地封锁（俄罗斯这条本轮只有二手来源） | 🌐 社媒电商（WARN） | 同上 | 2026-10-16 |
| Telegram | — | 中国大陆、伊朗封锁。越南 2025-05 封过，2025-07-10 已解除 | ✈️ 通讯（WARN） | https://explorer.ooni.org/findings/2025-vietnam-blocked-telegram | 2026-10-16 |
| Discord | — | 土耳其（2024-10 法院令）、俄罗斯（2024-10-08）至今封锁 | ✈️ 通讯（WARN） | https://www.reuters.com/technology/turkey-blocks-instant-messaging-platform-discord-2024-10-09/ | 2026-10-16 |
| WhatsApp / FaceTime / Signal 语音视频通话 | — | 阿联酋全境封 WhatsApp 通话（TDRA 许可制，文字消息正常）；卡塔尔时好时坏。阿曼、沙特、埃及、约旦看运营商和时间，不是固定规则 | ✈️ 通讯：出口避开阿联酋、卡塔尔（WARN） | https://www.reuters.com/sustainability/society-equity/which-countries-have-blocked-whatsapp-2025-08-14/ | 2026-10-16 |
| PayPal / Stripe / Wise 等支付 | 按账户所在国使用 | 风控讨厌机房 IP 和频繁换 IP | 🏠 美国住宅（原有硬规则） | 本轮未逐国核对（Stripe 官网的国家列表需要 JS 才显示） | 2026-10-16 |

**各分组在脚本里的"避开地区"（`platform-regions.yaml` → `groups`）**，所有分组都额外避开中国大陆：

| 分组 | 避开 | 级别 |
|---|---|---|
| 🏠 美国住宅 | CN HK MO RU BY IR KP CU SY VE AF MM YE | FAIL |
| 🤖 ChatGPT / 🛟 ChatGPT·机场备用 | CN HK MO RU BY IR KP CU SY VE | FAIL |
| 🔍 Google | CN RU BY IR KP CU SY | WARN |
| 🌐 社媒电商 | CN HK IN RU IR | WARN |
| ✈️ 通讯 | CN IR RU TR AE QA | WARN |
| 📺 国外媒体 / 🛠️ 开发者 | CN | WARN |

## 二、预测市场 / 加密交易所（只做说明，不做分流）

> **合规提示：** 下面这些平台出于监管和制裁原因限制部分地区。请遵守平台条款和你所在地的法律。
> 它们的条款明确禁止用 VPN / 代理改变所在地，违反可能被封号、强制平仓。
> **本 Skill 不提供、也不会生成任何用来绕过地区限制或制裁的分组**（测试会检查这一点）。这些名单只用来让你知道自己能不能用。

| 平台 | 完全不服务 | 部分限制 | 来源 | 核对日期 |
|---|---|---|---|---|
| Polymarket | 伊朗、叙利亚、古巴、朝鲜、乌克兰克里米亚 / 顿涅茨克 / 卢甘斯克（OFAC 制裁，不能下单也不能平仓） | **只能平仓（网页 + API）：** 澳大利亚、白俄罗斯、比利时、布隆迪、巴西、加拿大 BC/安大略/阿尔伯塔/魁北克、中非、刚果（金）、埃塞俄比亚、法国、德国、伊拉克、意大利、黎巴嫩、利比亚、缅甸、新西兰、尼加拉瓜、朝鲜、波兰、俄罗斯、新加坡、索马里、斯洛伐克、南苏丹、苏丹、台湾、泰国、英国、美国（含本土外小岛屿）、委内瑞拉、也门、津巴布韦。**只能平仓（仅网页）：** 爱尔兰、日本、马耳他（仅体育）、荷兰、韩国 | https://docs.polymarket.com/polymarket-learn/FAQ/geoblocking | 2026-10-16 |
| Binance（binance.com） | 美国（含海外美国公民）、加拿大、荷兰、古巴、朝鲜、伊朗、克里米亚、顿涅茨克、卢甘斯克 | 条款称部分国家部分服务受限，名单不完整 | https://www.binance.com/en/terms（官网拦截自动抓取，本轮通过两份独立的二手转述核对，列表更新于 2026-01-05） | 2026-10-16 |
| OKX（国际站） | 阿富汗、加拿大、古巴、香港、伊朗、印度、日本、马来西亚、尼泊尔、朝鲜、叙利亚、乌克兰被占区、乌兹别克斯坦、美国部分地区及全部海外领地 | 澳大利亚、巴哈马、巴西、厄立特里亚、俄罗斯、韩国、英国：部分产品受限 | https://www.okx.com/help/risk-compliance-disclosure | 2026-10-16 |
| Bybit（国际站） | 美国、中国大陆、香港、新加坡、加拿大、朝鲜、古巴、伊朗、乌兹别克斯坦、苏丹、叙利亚、乌克兰被占区；迪拜（仅 BVAPO 主体） | — | https://www.bybit.com/en/help-center/article/Service-Restricted-Countries | 2026-10-16 |
| Coinbase | 受 OFAC 等制裁的地区（从这些地区登录会被拒） | 支持国家列表见官网 | https://help.coinbase.com/en/coinbase/managing-my-account/other/prohibited-regions | 2026-10-16 |

## 三、报告里没被采纳或没核实的说法

- "AI 平台排除部分中亚国家"：**不成立**。Anthropic 和 OpenAI 的名单都包含哈萨克斯坦、吉尔吉斯斯坦、塔吉克斯坦、土库曼斯坦、乌兹别克斯坦。
- "Gemini 不支持香港"：**已过时**。Google 当前名单包含香港和澳门（本 Skill 仍让 Gemini 走美国住宅，不受影响）。
- "Polymarket 只能平仓的是 SG / PL / TH / TW"：**不完整**。官方的只能平仓名单有三十多个地区，包括美国、英国、法国、德国（见上表）。
- 埃及、沙特、阿曼的 VoIP："全面封锁"**不准确**，更接近"看运营商、时好时坏"。只有阿联酋是明确的全境封锁。
- Stripe / PayPal 的逐国支持名单、AWS Bedrock 的区域：**本轮未核实**，和出口分流关系不大，表里没有采用。
- "集合 A / P 的并集、交集"这类推导：没有对应的官方来源，只作为背景阅读，不写进规则。
