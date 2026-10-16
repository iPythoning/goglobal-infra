# CheckCC signals → where this Skill checks them

Source: [CheckCC](https://github.com/yacuo/check-cc.git) v1.1.1. Copyright (c) 2026 yacuo / CheckCC, MIT
([THIRD_PARTY/check-cc-LICENSE](../THIRD_PARTY/check-cc-LICENSE)). Live site: https://checkcc.org.

The rules are ported unchanged: same weights, patterns, thresholds and JS rounding.
- In the real browser: `assets/envcheck/engine.js`, served by `acceptance.py envcheck`.
- Outside the browser: `scripts/envcheck_engine.py`, the scripted estimate inside `acceptance.py run`.

`scripts/tests/test_p2.py::CheckCCParity` checks both ports against outputs of the upstream TypeScript on 12 sample environments.

## Score

**rawScore** = sum of the browser contributions + 20 when the exit country is CN, capped at 100. Each contribution is `round(score × weight)`.

| rawScore | Upstream label | Acceptance status |
|---|---|---|
| 0 | supported (完美支持) | pass |
| 1–30 | light (轻度风险) | warn |
| 31–69 | high (高危风险) | warn |
| ≥ 70 | restricted (封号风险) | fail |

The region profile (cn / ru / ir) is matched on timezone, language, locale and the browser/device patterns. Upstream computes it in the browser **without** the country. We report that number as `regionScore`, plus `regionScoreWithExit`, which includes the exit country.

Where each signal is checked:
- **Script**: `acceptance.py run`. No browser is needed.
- **Page**: the local envcheck page in the real browser.
- **Ext**: our own addition, weight 0, never added to the score.

## Weighted signals (upstream)

| Signal | Weight | Rule (score) | Script | Page | Remediation |
|---|---|---|---|---|---|
| timezone | 26 | Asia/Shanghai, Urumqi, Chongqing, Harbin, Kashgar = 1; Hong_Kong, Macau, Taipei = 0.6 | yes: OS zone + `TZ` (`env.timezone`, `env.tz_var`) | yes: `Intl` timeZone | Asia/Singapore (same UTC+8): `--fix` runs systemsetup / tzutil / timedatectl after you type y |
| language | 20 | any of `^zh-cn`, `zh-hans`, `^zh$` = 1; other `zh*` = 0.5 | yes: Chromium `intl.accept_languages`, Firefox prefs, macOS AppleLanguages (`browser.lang`) | yes: `navigator.languages` + Accept-Language header | Put English (US) first in the browser language list |
| languageVariant | 12 | any zh-TW/HK/MO/Hant or zh-CN/SG/Hans/zh entry = 1 | yes | yes | Remove Chinese from the list, or accept the residual |
| chineseFonts | 16 | SC fonts: min(1, 0.75 + 0.08·n); only TC fonts: 0.5 | estimate: font files mapped to the probed families | yes: canvas width test, same as upstream | Disable add-on fonts. Built-in macOS/Windows CJK fonts are a residual. |
| vendorFonts | 10 | ≥ 2 vendor fonts = 1; 1 = 0.8 | estimate | yes | Disable MiSans / HarmonyOS Sans / OPPO Sans / Alibaba PuHuiTi / FZ fonts if you don't use them |
| domesticBrowser | 8 | WeChat/QQ/UC/Quark/Baidu/MIUI/Huawei/OPPO/vivo/360/Sogou/2345/LB in the UA or brands = 1 | no (needs the real UA) | yes | Use Chrome / Edge / Safari / Firefox |
| domesticDevice | 6 | harmonyos = 1; huawei/honor/xiaomi/redmi/oppo/vivo/realme/oneplus/miui = 0.7 | no | yes | Use another device or a desktop browser (residual) |
| locale | 6 | `Intl` locale zh-CN/Hans/zh = 1; other zh = 0.5 | yes: OS region / LANG (`env.locale`) | yes | Browser UI language English; OS region US / Singapore |
| timezoneOffset | 4 | UTC+8 = 0.7 | yes | yes | Residual while you stay on UTC+8 |
| emojiStyle | 4 | Android/Harmony/Windows UA = 0.4; Apple = 0.2 | yes: OS part of the UA | yes | Residual (operating system) |
| country | 20 | exit country CN | yes: claude.ai trace `loc` (`exit.*`) | yes: claude.ai trace / ipinfo | TUN on, residential line selected |

## Informational signals (upstream weight 0)

| Signal | Where | Notes |
|---|---|---|
| browser, os, device | Page | Shown in the page table |
| proxyCountry, ipAddress, browserIpLocation, browserIpAsn, browserIpOrg | Page (ipinfo.io IPv4 + IPv6, claude.ai trace); script (traces, IPs masked) | ASN / org show whether the exit is residential or datacenter. Cross-check the IP type and risk on ippure.com. |
| IP metrics: ipv4, ipv6, asn, asnOwner, company, longitude, latitude, isp | Page: ipinfo fields | ipType and risk come from CheckCC's server and IPPure; they are not computed locally. |
| ipType, risk (server-side intelligence) | External: checkcc.org, ippure.com | Upstream's open-source `ipIntel` service is disabled; we don't call paid IP APIs. |
| Steps: language, timezone, network, dns, runtime | Script: `dns.leak` (3 resolvers), `os.dns`, `tun`; page: runtime | The DNS step is stronger in the script (browserleaks / fastly / surfshark resolver echo) |

## Extensions (ours, weight 0)

| Signal | Where | Why | Remediation |
|---|---|---|---|
| runtimeContainer | Page: `navigator.webdriver`, `; wv)`, WeChat/QQ/Alipay/DingTalk/Lark WebViews, HeadlessChrome, Electron | In-app and automation browsers are easy to fingerprint | Use a normal browser window |
| webrtcLocalIp | Page: host candidates without STUN; script: `browser.webrtc` policy | A LAN / CN IP leaking past TUN | `WebRtcIPHandlingPolicy=default_public_interface_only` (offered by `--fix`); Firefox `media.peerconnection.ice.default_address_only` |
| regionConsistency | Page + script (`env.consistency`) | Exit country vs OS timezone vs locale vs browser languages vs `Intl` locale | Align them with the exit |
| exitTimezoneMatch | Page | Exit IP timezone on a different continent from the browser's | Informational |
| acceptLanguage | Page (server sees the header) | Every site sees this header | Language order |
| *_PROXY env, system proxy, ANTHROPIC_BASE_URL relay, TUN, OS DNS | Script only | IPPure items CheckCC does not cover | See `acceptance.py` output |

## External cross-checks (kept)

- https://ippure.com/claude.html — the user's final acceptance standard. Record it with `acceptance.py record --page ippure`.
- https://checkcc.org — the same rules plus its server view. Record it with `acceptance.py record --page checkcc`. Don't click its sponsor links.

Both sites and every host they call (checkcc.org, api.checkcc.org, ping0.cc, ipapi.co, ipinfo.io, …) route via 🏠 美国住宅 (`modules/ai.yaml`).

No score proves an account is safe. A low score only removes avoidable environment signals.
