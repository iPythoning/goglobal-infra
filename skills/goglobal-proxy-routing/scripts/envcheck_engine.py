"""Python port of assets/envcheck/engine.js — CheckCC v1.1.1 scoring rules for the scripted (outside-the-browser) estimate.

Source: https://github.com/yacuo/check-cc.git (tag v1.1.1: src/detection/client-engine.ts, scoring.ts, config/signals.ts,
src/regions/index.ts). Copyright (c) 2026 yacuo / CheckCC. MIT License — see THIRD_PARTY/check-cc-LICENSE.
Weights, patterns, thresholds and JS rounding kept identical; tests/test_envcheck.py checks parity with upstream outputs.
"""
import math, re

SIGNAL_CONFIG = {"timezone": 26, "language": 20, "languageVariant": 12, "chineseFonts": 16, "vendorFonts": 10, "domesticBrowser": 8,
                 "domesticDevice": 6, "locale": 6, "timezoneOffset": 4, "emojiStyle": 4, "country": 20, "proxyCountry": 0, "ipAddress": 0,
                 "browserIpLocation": 0, "browserIpOrg": 0, "os": 0}
REGION_PROFILES = [
    {"code": "cn", "countries": ["CN"], "timezones": ["Asia/Shanghai", "Asia/Urumqi", "Asia/Chongqing", "Asia/Harbin", "Asia/Kashgar"],
     "languages": ["zh-cn", "zh-hans", "zh"], "browserPatterns": ["micromessenger", "qqbrowser", "quark", "ucbrowser", "baidu", "miuibrowser", "huaweibrowser", "360"],
     "devicePatterns": ["huawei", "honor", "xiaomi", "redmi", "oppo", "vivo", "harmonyos", "realme", "oneplus"],
     "weights": {"country": 34, "timezone": 24, "language": 18, "browser": 8, "device": 8, "locale": 8}},
    {"code": "ru", "countries": ["RU"], "timezones": ["Europe/Moscow", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Novosibirsk", "Asia/Vladivostok"],
     "languages": ["ru"], "browserPatterns": ["yabrowser", "yandex", "mail.ru"], "devicePatterns": ["android", "windows"],
     "weights": {"country": 38, "timezone": 26, "language": 22, "browser": 8, "device": 2, "locale": 4}},
    {"code": "ir", "countries": ["IR"], "timezones": ["Asia/Tehran"], "languages": ["fa", "fa-ir"], "browserPatterns": [], "devicePatterns": [],
     "weights": {"country": 46, "timezone": 28, "language": 20, "browser": 2, "device": 0, "locale": 4}},
]
CN_TZ = ["Asia/Shanghai", "Asia/Urumqi", "Asia/Chongqing", "Asia/Harbin", "Asia/Kashgar"]
NEAR_TZ = ["Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei"]
SC_FONTS = ["Microsoft YaHei", "Microsoft JhengHei", "PingFang SC", "Hiragino Sans GB", "STHeiti", "STSong", "SimSun", "SimHei", "Noto Sans CJK SC",
            "Source Han Sans SC", "WenQuanYi Micro Hei"]
TC_FONTS = ["PingFang TC", "Heiti TC", "Hiragino Sans CNS", "Noto Sans CJK TC", "Source Han Sans TC", "MingLiU", "PMingLiU"]
VENDOR_FONTS = ["MiSans", "HarmonyOS Sans", "OPPO Sans", "vivo Sans", "Honor Sans", "Alibaba PuHuiTi", "WPS Fangzheng", "FZLanTingHeiS"]
DOMESTIC_BROWSERS = ["micromessenger", "qqbrowser", "mqqbrowser", "quark", "ucbrowser", "ucweb", "baiduboxapp", "baidubrowser", "miuibrowser", "mibrowser",
                     "huaweibrowser", "heytapbrowser", "oppobrowser", "vivobrowser", "360se", "360ee", "qihoobrowser", "sogoumobilebrowser", "2345browser", "lbbrowser"]
DOMESTIC_DEVICES = ["harmonyos", "huawei", "honor", "xiaomi", "redmi", "oppo", "vivo", "realme", "oneplus", "miui"]
# file-name patterns → the font family names CheckCC probes (for the scripted estimate from installed font files)
FONT_FILE_MAP = {"Microsoft YaHei": r"msyh|microsoft ?yahei", "Microsoft JhengHei": r"msjh|jhenghei", "PingFang SC": r"pingfang",
                 "PingFang TC": r"pingfang", "Hiragino Sans GB": r"hiragino ?sans ?gb|hiraginosansgb", "Hiragino Sans CNS": r"hiragino ?sans ?cns",
                 "STHeiti": r"stheiti", "Heiti TC": r"stheiti|heiti ?tc", "STSong": r"stsong|songti", "SimSun": r"simsun", "SimHei": r"simhei",
                 "Noto Sans CJK SC": r"notosanscjk|noto ?sans ?cjk ?sc|notosanssc", "Noto Sans CJK TC": r"notosanscjk|noto ?sans ?cjk ?tc|notosanstc",
                 "Source Han Sans SC": r"sourcehansans(sc|cn)?|source ?han ?sans ?sc", "Source Han Sans TC": r"sourcehansans(tc|tw)|source ?han ?sans ?tc",
                 "WenQuanYi Micro Hei": r"wqy-microhei|wenquanyi ?micro", "MingLiU": r"mingliu", "PMingLiU": r"mingliu",
                 "MiSans": r"misans", "HarmonyOS Sans": r"harmonyos", "OPPO Sans": r"opposans|oppo ?sans", "vivo Sans": r"vivosans|vivo ?sans",
                 "Honor Sans": r"honorsans|honor ?sans", "Alibaba PuHuiTi": r"alibaba.?puhui", "WPS Fangzheng": r"^fz|fangzheng|wps",
                 "FZLanTingHeiS": r"fzlantinghei|fzlth"}


def js_round(x):
    return int(math.floor(x + 0.5))


def sig(id_, value, score, ext=False):
    w = SIGNAL_CONFIG.get(id_, 0); s = max(0, min(1, score))
    return {"id": id_, "value": "unknown" if value in (None, "") else str(value), "score": s, "weight": 0 if ext else w,
            "contribution": 0 if ext else js_round(s * w), "ext": ext}


def match_any(value, patterns):
    low = value.lower()
    return next((p for p in patterns if p.lower() in low), None)


def includes_lower(lst, value):
    v = value.lower()
    return any(i.lower() in v or v in i.lower() for i in lst)


def browser_name(ua):
    if re.search(r"Edg/", ua): return "Microsoft Edge"
    if re.search(r"OPR/", ua): return "Opera"
    if re.search(r"YaBrowser", ua, re.I): return "Yandex Browser"
    if "Chrome/" in ua and "Chromium" not in ua: return "Chrome"
    if "Safari/" in ua and "Chrome/" not in ua: return "Safari"
    if "Firefox/" in ua: return "Firefox"
    if re.search(r"MicroMessenger", ua, re.I): return "WeChat in-app browser"
    return "unknown browser"


def os_name(ua, platform):
    p = f"{ua} {platform or ''}"
    for rx, n in ((r"harmonyos", "HarmonyOS"), (r"android", "Android"), (r"iphone|ipad|ios", "iOS"), (r"mac os|macintosh|macintel", "macOS"),
                  (r"windows nt", "Windows"), (r"linux", "Linux")):
        if re.search(rx, p, re.I): return n
    return platform or "unknown system"


def collect_signals(snap):
    langs = snap.get("languages") or []; tz = snap.get("timezone"); loc = snap.get("locale"); ua = snap.get("userAgent") or ""
    platform = snap.get("platform"); brands = snap.get("brands") or ""; fonts = set(snap.get("fonts") or [])
    sc = [f for f in SC_FONTS if f in fonts]; tc = [f for f in TC_FONTS if f in fonts]; vendor = [f for f in VENDOR_FONTS if f in fonts]
    dom_b = match_any(f"{ua.lower()} {brands.lower()}", DOMESTIC_BROWSERS)
    dom_d = match_any(f"{ua.lower()} {platform or ''}", DOMESTIC_DEVICES)
    variant = "Traditional Chinese" if any(re.search(r"zh-(tw|hk|mo)|zh-hant", l, re.I) for l in langs) else \
        "Simplified Chinese" if any(re.search(r"zh-cn|zh-sg|zh-hans|zh", l, re.I) for l in langs) else None
    off = snap.get("offsetHours", 0)
    tzs = 1 if (tz or "") in CN_TZ else 0.6 if (tz or "") in NEAR_TZ else 0
    ls = 1 if any(re.search(r"^zh-cn|zh-hans|^zh$", l, re.I) for l in langs) else 0.5 if any(re.match(r"zh", l, re.I) for l in langs) else 0
    los = 1 if re.search(r"zh-cn|zh-hans|^zh$", loc or "", re.I) else 0.5 if re.match(r"zh", loc or "", re.I) else 0
    fs = min(1, 0.75 + 0.08 * len(sc)) if sc else 0.5 if tc else 0
    vs = 1 if len(vendor) >= 2 else 0.8 if len(vendor) == 1 else 0
    ds = 1 if dom_d == "harmonyos" else 0.7 if dom_d else 0
    emoji_s = 0.4 if re.search(r"android|harmonyos|windows", ua, re.I) else 0.2 if re.search(r"iphone|ipad|mac os", ua, re.I) else 0
    offs = f"UTC{'+' if off >= 0 else ''}{off:g}" if isinstance(off, (int, float)) else "UTC?"
    return [sig("timezone", tz, tzs), sig("language", ", ".join(langs), ls), sig("languageVariant", variant or "no Chinese variant", 1 if variant else 0),
            sig("chineseFonts", ("SC fonts: " + " / ".join(sc)) if sc else ("TC fonts: " + " / ".join(tc)) if tc else "none", fs),
            sig("vendorFonts", " / ".join(vendor) or "none", vs), sig("domesticBrowser", dom_b or browser_name(ua), 1 if dom_b else 0),
            sig("browser", f"{browser_name(ua)} / {os_name(ua, platform)}", 0), sig("domesticDevice", dom_d or "none", ds),
            sig("device", os_name(ua, platform), 0), sig("os", os_name(ua, platform), 0), sig("locale", loc, los),
            sig("timezoneOffset", offs, 0.7 if off == 8 else 0), sig("emojiStyle", ua and os_name(ua, platform) or "unknown", emoji_s)]


def evaluate_access(langs, tz, loc, ua, country=None):
    ua = (ua or "").lower(); ll = [l.lower() for l in langs or []]
    best = None
    for p in REGION_PROFILES:
        parts = {"country": 1 if country and country.upper() in p["countries"] else 0, "timezone": 1 if tz and tz in p["timezones"] else 0,
                 "language": 1 if any(includes_lower(p["languages"], l) for l in ll) else 0,
                 "locale": 1 if loc and includes_lower(p["languages"], loc) else 0,
                 "browser": 1 if any(x in ua for x in p["browserPatterns"]) else 0, "device": 0.7 if any(x in ua for x in p["devicePatterns"]) else 0}
        total = sum(js_round(v * p["weights"].get(k, 0)) for k, v in parts.items() if p["weights"].get(k, 0) > 0)
        sc = min(100, total)
        if best is None or sc > best[1]: best = (p["code"], sc)
    return (best[0], best[1]) if best and best[1] > 0 else (None, 0)


def signals_score(signals, country=None):
    t = sum(s["contribution"] for s in signals if s["contribution"] > 0)
    if country and country.upper() == "CN": t += SIGNAL_CONFIG["country"]
    return min(100, t)


def level(score):
    return "restricted" if score >= 70 else "high" if score >= 31 else "light" if score > 0 else "supported"


def evaluate(snap):
    s = collect_signals(snap)
    region, rscore = evaluate_access(snap.get("languages"), snap.get("timezone"), snap.get("locale"), snap.get("userAgent"))
    raw = signals_score(s, snap.get("country"))
    return {"rawScore": raw, "level": level(raw), "matchedRegion": region, "regionScore": rscore, "signals": s}


def fonts_from_files(names):
    low = [n.lower() for n in names]
    return sorted({fam for fam, rx in FONT_FILE_MAP.items() if any(re.search(rx, n) for n in low)})


REMEDIATION = {
    "timezone": "Switch the OS timezone to Asia/Singapore (same UTC+8) or your exit IP's zone; restart the browser.",
    "language": "Move English (United States) to the top of the browser language list (chrome://settings/languages).",
    "languageVariant": "Any zh-* entry counts; remove Chinese from the browser language list if you can, or keep it last.",
    "chineseFonts": "Partly fixable: built-in macOS/Windows CJK fonts stay; disable add-on Chinese fonts you do not need.",
    "vendorFonts": "Disable vendor fonts (MiSans, HarmonyOS Sans, Alibaba PuHuiTi, WPS/FZ fonts) in Font Book / Settings → Fonts if unused.",
    "domesticBrowser": "Use Chrome / Edge / Safari / Firefox for Claude, not WeChat/QQ/UC/Quark/360/Huawei browsers.",
    "domesticDevice": "Use a non-domestic-brand device or a desktop browser for Claude (not fixable by settings).",
    "locale": "Intl locale follows the browser UI language / OS region: set the browser UI to English and the OS region to US/Singapore.",
    "timezoneOffset": "UTC+8 itself is weak; changing to Asia/Singapore keeps +8 (residual). Only a non-+8 zone removes it.",
    "emojiStyle": "Residual: derived from the OS in the user agent; not fixable by settings.",
    "country": "The page sees a CN exit: TUN on, select the residential line, make sure the check site routes via 🏠 美国住宅.",
    "runtimeContainer": "Open Claude in a normal browser window, not an in-app WebView / automation / headless browser.",
    "webrtcLocalIp": "Set WebRtcIPHandlingPolicy=default_public_interface_only (acceptance.py --fix) or Firefox media.peerconnection.ice.default_address_only.",
    "exitTimezoneMatch": "Informational: set the OS timezone to the exit IP's zone, or Asia/Singapore if you keep UTC+8 working hours.",
    "regionConsistency": "Make timezone, first browser language and Intl locale consistent with the exit country (see the items above).",
}
