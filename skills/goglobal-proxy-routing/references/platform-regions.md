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
| Signal | — | 中国大陆、伊朗、俄罗斯（Roskomnadzor 2024-08-09）当地封锁 | ✈️ 通讯（WARN；原先在默认代理，本轮移入通讯） | https://www.reuters.com/technology/signal-messenger-blocked-russia-says-roskomnadzor-ifax-2024-08-09/ | 2026-10-16 |
| Shopify（商家后台 / 店铺） | 仅制裁地区：古巴、伊朗、朝鲜、叙利亚、克里米亚、顿涅茨克、卢甘斯克 | 没有其他出口国限制；重点是**一个店铺账号固定一个出口**。eBay / Etsy / Pinterest / Snapchat 同组（本轮未逐个核对条款） | 🌐 社媒电商（固定出口） | https://help.shopify.com/en/manual/compliance/legal/unsupported-countries-and-regions | 2026-10-16 |
| AWS / Azure / DigitalOcean / Vultr / Linode / Hetzner / Oracle Cloud 控制台 | 制裁地区（各家条款） | **本轮未逐家核实**。登录地频繁变化会触发风控 / MFA，选定一个出口别来回换。Google Cloud 控制台跟 🔍 Google 走（google.com 同身份）；Cloudflare 控制台跟 cloudflare.com 走 🏠 住宅（原有 IP 检测规则） | 🛠️ 开发者（规则放在 Amazon 规则集之前，AWS 不再被 🌐 社媒电商吞掉） | 未核实 | 2026-10-16 |
| Amazon Bedrock / Azure OpenAI / Vertex AI（云上的 AI API） | 同各 AI 平台 | 域名挂在云厂商下面（amazonaws.com / azure.com / googleapis.com），本轮显式加规则，**仍走 🏠 美国住宅**，不跟开发者 / Google 组走 | 🏠 美国住宅（原有硬规则） | — | 2026-10-16 |
| PayPal / Stripe / Wise / Paddle / Lemon Squeezy / Square / Adyen / Checkout.com 等支付 | 按账户所在国使用 | 风控讨厌机房 IP 和频繁换 IP（Paddle 等本轮新增；不加银行 / 券商，避免误判） | 🏠 美国住宅（原有硬规则） | 本轮未逐国核对（Stripe 官网的国家列表需要 JS 才显示） | 2026-10-16 |

**各分组在脚本里的"避开地区"（`platform-regions.yaml` → `groups`）**，所有分组都额外避开中国大陆：

| 分组 | 避开 | 级别 |
|---|---|---|
| 🏠 美国住宅 | CN HK MO RU BY IR KP CU SY VE AF MM YE | FAIL |
| 🤖 ChatGPT / 🛟 ChatGPT·机场备用 | CN HK MO RU BY IR KP CU SY VE | FAIL |
| 🔍 Google | CN RU BY IR KP CU SY | WARN |
| 🌐 社媒电商 | CN HK IN RU IR | WARN |
| ✈️ 通讯 | CN IR RU TR AE QA | WARN |
| 📺 国外媒体 / 🛠️ 开发者 | CN | WARN |
| ₿ 加密 | CN HK MO US GB RU BY IR KP CU SY | CN / HK = **FAIL**，其余 WARN |

## 二、₿ 加密（只放非托管链上工具）

新分组「₿ 加密」（`modules/crypto.yaml`，默认关闭，`answers.yaml` 里 `modules.crypto: true` 打开）。
默认出口：🇯🇵 日本·稳定 → 🇸🇬 新加坡·稳定 → 🇹🇼 台湾·稳定。**不放香港 / 大陆**（硬规则，FAIL）；也不放美国 / 英国，
因为下表里被分流的前端在这两地不服务（Raydium 不服务美国居民，pump.fun 不服务英国）。

> **合规提示：** 中国大陆监管把虚拟货币相关业务定性为非法金融活动，个人参与的风险自担、不受法律保护。请遵守你所在地的法律和各平台条款。
> Phantom 的条款禁止"通过 IP 代理掩饰所在地"，pump.fun、Jupiter、GMGN 的条款禁止用 VPN / 代理绕过地区限制。
> 本分组只是给这些工具一个**稳定、低延迟**的出口（原来它们也走默认代理），**不是**为了绕过任何平台的地区或 KYC 限制。

**进本组的（条款没有把中国大陆列为禁止地区）：**

| 类别 | 平台（域名） | 平台自己的地区限制 | 来源 | 核对日期 |
|---|---|---|---|---|
| 钱包 | Phantom（phantom.app / phantom.com） | 仅制裁地区：古巴、伊朗、朝鲜、苏丹、乌克兰被占区；另禁止"用 IP 代理掩饰所在地" | https://phantom.com/terms | 2026-10-16 |
| 钱包 / RPC | MetaMask（metamask.io）+ 默认 RPC Infura（infura.io） | MetaMask 本身各国可用；Infura 不服务伊朗、朝鲜、古巴、叙利亚、乌克兰被占区（美国制裁） | https://support.metamask.io/privacy-and-security/can-i-use-metamask-in-my-country/ | 2026-10-16 |
| 钱包 | Rabby（rabby.io / debank.com） | 本轮未找到地区名单（未核实） | — | 2026-10-16 |
| RPC | Alchemy（alchemy.com） | 美国全面制裁地区（二手核对） | https://www.alchemy.com/policies/terms | 2026-10-16 |
| RPC | Helius、QuickNode、Solana 官方 RPC（solana.com） | 本轮未找到地区名单（未核实，按制裁地区理解） | — | 2026-10-16 |
| 浏览器 | Solscan、Etherscan（含 Basescan / Arbiscan）、Solana Explorer | 未核实 | — | 2026-10-16 |
| 行情 | DEX Screener | 美国禁运 / "支持恐怖主义"国家 | https://docs.dexscreener.com/privacy/terms-and-conditions | 2026-10-16 |
| 行情 | Birdeye、CoinGecko / GeckoTerminal、CoinMarketCap、DefiLlama | 未找到地区名单（未核实） | — | 2026-10-16 |
| DEX 前端 | Raydium（raydium.io） | 白俄罗斯、中非、刚果（金）、朝鲜、乌克兰被占区、古巴、伊朗、利比亚、索马里、苏丹、南苏丹、叙利亚、**美国**、也门、津巴布韦 → 本组不放美国出口 | https://raydium.io/docs/disclaimer/ | 2026-10-16 |
| 发币平台 | pump.fun | 第 32 条：**英国**、古巴、伊朗、朝鲜、叙利亚、俄罗斯、白俄罗斯、乌克兰被占区 + 全面制裁地区；永续合约功能不对美国人开放；禁止用 VPN / 代理规避 → 本组不放英国 / 美国出口 | https://pump.fun/docs/terms-and-conditions | 2026-10-16 |
| DEX 前端 | Uniswap（uniswap.org） | 美国全面制裁地区 | https://support.uniswap.org/hc/en-us/articles/40074478311437-Uniswap-Labs-Terms-of-Service | 2026-10-16 |

**故意不进本组（也不进任何特殊分组，照旧走 🚀 默认代理）**，`check_invariants.py` 第 10 条会检查它们不会命中 ₿ 加密 / 住宅 / ChatGPT：

| 平台 | 原因 |
|---|---|
| Polymarket、OKX、Binance、Bybit、Coinbase、Gemini（gemini.com 交易所）、Backpack Exchange | 预测市场 / KYC 托管交易所：地区和 KYC 限制由平台自己执行，本 Skill 不为它们做任何分流（见第三节）。**gemini.com 原先会被 `DOMAIN-KEYWORD,gemini` 拉进美国住宅，本轮已修正**。 |
| OKX Web3 钱包 | 和交易所同域名（web3.okx.com），分不开 → 跳过 |
| Jupiter（jup.ag） | 条款明确：不服务美国、**中国**、新加坡等地的钱包，禁止用 VPN 规避（https://developers.jup.ag/docs/legal/terms-of-use） |
| GMGN（gmgn.ai） | 永续合约条款限制美国、**中国**，和主站同一域名（https://gmgn.ai/static/dex-tos.html）；主站条款只列阿富汗、古巴、伊朗、朝鲜、叙利亚 |
| Photon（photon-sol.tinyastro.io） | 条款禁止"加密交易或 DeFi 被法律禁止或限制的地区"使用，中国大陆属于这种情况 |

## 三、预测市场 / 加密交易所（只做说明，不做分流）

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

## 三·五、国内托管的 AI 一律直连（设计决定，2026-10-17）

- **直连**：DeepSeek（deepseek.com、deepseeksvc.com，含 api.deepseek.com / chat.deepseek.com）、Kimi 国内版（kimi.com、moonshot.cn）、通义千问国内版（tongyi.com、qianwen.com 等）、豆包（doubao.com）、智谱国内版（bigmodel.cn、chatglm.cn、zhipuai.cn）。
- **原因**：服务器在中国大陆。主人的 OpenCode 用的是 DeepSeek 国内接口，绕美国住宅只会更慢；这些也不是住宅规则要防的封号风险。
- **怎么保证不被悄悄改掉**：`modules/ai.yaml`（ai 槽）为每个域名写一条显式 `DOMAIN-SUFFIX,…,DIRECT`，排在 AI 目录之前；`platform-regions.yaml` 的 `china_hosted_ai` 是唯一名单；`scripts/tests/test_china_ai_direct.py` 检查两者一致、这些域名都匹配到 DIRECT、AI 目录里不出现它们。
- **不在此列（继续走 🏠 美国住宅）**：z.ai（智谱海外平台，新加坡公司运营、服务和数据都在新加坡；核对来源 https://docs.z.ai/legal-agreement/privacy-policy ）、kimi.ai / moonshot.ai（Kimi 海外版）。
- qwen.ai、minimaxi.com、dashscope 仍按 geosite category-ai-cn / base.yaml 直连，未改动。

## 四、报告里没被采纳或没核实的说法

- "AI 平台排除部分中亚国家"：**不成立**。Anthropic 和 OpenAI 的名单都包含哈萨克斯坦、吉尔吉斯斯坦、塔吉克斯坦、土库曼斯坦、乌兹别克斯坦。
- "Gemini 不支持香港"：**已过时**。Google 当前名单包含香港和澳门（本 Skill 仍让 Gemini 走美国住宅，不受影响）。
- "Polymarket 只能平仓的是 SG / PL / TH / TW"：**不完整**。官方的只能平仓名单有三十多个地区，包括美国、英国、法国、德国（见上表）。
- 埃及、沙特、阿曼的 VoIP："全面封锁"**不准确**，更接近"看运营商、时好时坏"。只有阿联酋是明确的全境封锁。
- Stripe / PayPal 的逐国支持名单、AWS Bedrock 的区域：**本轮未核实**，和出口分流关系不大，表里没有采用。
- "集合 A / P 的并集、交集"这类推导：没有对应的官方来源，只作为背景阅读，不写进规则。
- 第二轮（分组重排）未逐一核实、表里标"未核实"的：Rabby / DeBank、Helius、QuickNode、Solscan、Etherscan、Birdeye、CoinGecko、CoinMarketCap、DefiLlama 的地区名单；
  AWS / Azure / DigitalOcean / Vultr / Linode / Hetzner / Oracle Cloud 的控制台地区限制；eBay / Etsy / Pinterest / Snapchat 的条款。Alchemy 只有二手核对。
