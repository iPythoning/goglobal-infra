# GoGlobal Infra

[內容站](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **官方入口**：實戰頁與一鍵指令 → https://ipythoning.github.io/goglobal-infra/#agent-prompt · 固定版本安裝包與 SHA-256 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz

給**網路封鎖／強審查地區**使用者的出海網路基礎建設：可審閱的 mihomo / Clash 分流、固定出口與 DNS／WebRTC 分層驗收。**不保證零封號、匿名或零中斷。**

主 Skill：[goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)

---

## 痛點 Pain

在中國大陸、伊朗、俄羅斯、越南、緬甸、部分中東與中亞等地，使用 ChatGPT／Claude、X／Instagram／TikTok／LinkedIn、Telegram／Discord 時，常見痛點是：

- **機房／共享 VPN** 被判高風險（驗證碼、拒登）
- **DNS／WebRTC／IPv6 洩漏** 造成「出口在美國、痕跡在本地」
- **全流量同一節點** 導致社媒地區錯配與 AI 風控疊加
- **ChatGPT 反覆 reconnecting**、**Reality 被牆** 卻沒有可執行手冊
- **時區／語言／字體** 與出口不一致（見 [IPPure](https://ippure.com/claude.html)、[CheckCC](https://checkcc.org)）

公開政策（如 Anthropic 不支援地區）與社群檢測頁只說明風險訊號；本倉教你**分開量測與修復**，不聲稱可繞過服務條款。

## 功能 · 優勢

業務分流（住宅／ChatGPT VPS／社媒／串流／通訊／開發者）、不變量檢查、設定精靈、S8 驗收（IPPure + 本地 CheckCC 同口徑）、Reality 被牆手冊、可選 Cloudflare Worker 訂閱。詳見 [簡體說明](README.md) 與 [Skill](skills/goglobal-proxy-routing/SKILL.md)。

## 案例 Case

**IPPure**（[claude.html](https://ippure.com/claude.html)）一次脫敏截圖：美國出口、無 WebRTC 真實 IP、DNS 無本地業者解析器、綜合低風險；剩餘分數常來自本機字體等裝置層。

![IPPure Claude 環境檢測案例](docs/assets/cases/ippure-claude-acceptance.jpg)

**CheckCC**（[checkcc.org](https://checkcc.org)）交叉驗證；本地 `acceptance.py envcheck` 同源訊號（MIT，見 Skill `THIRD_PARTY/`）。案例≠帳號安全。

## 收益 · 價值

減少「網頁能開、帳號一直風控」；AI／支付／社媒分線；被牆時有手冊；Agent 可帶新手走完 S0–S9。把出海網路做成可重現工程，同時寫明政策與裝置指紋仍可能單獨觸發限制。

## 如何套用

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

對 Agent 說：「用 goglobal-proxy-routing 帶我從零設定」。或執行 `scripts/setup_wizard.py` → `validate.py` → `acceptance.py`，並用瀏覽器打開 IPPure／CheckCC。

## 分流一覽

```mermaid
flowchart LR
  A[瀏覽器 / AI CLI] --> B[代理或 TUN]
  B --> C{業務規則}
  C --> R[美國住宅 · Claude/支付]
  C --> G[ChatGPT · 固定 VPS]
  C --> S[社媒 / 串流 / 通訊 / 開發者]
  C --> D[預設代理]
```

大陸站與大陸 AI 可 DIRECT；國外 DoH 經住宅組；**無 DNS fallback**。完整表見 [README.md](README.md)。

倉庫僅含佔位符。相關：[shop.paibao.ai](https://shop.paibao.ai)
