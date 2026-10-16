/* envcheck engine — scoring and consistency rules ported from CheckCC v1.1.1
 * Source: https://github.com/yacuo/check-cc.git (tag v1.1.1, src/detection/{client-engine,scoring}.ts, src/detection/config/signals.ts,
 * src/regions/index.ts). Copyright (c) 2026 yacuo / CheckCC. MIT License — see THIRD_PARTY/check-cc-LICENSE.
 * Ported to dependency-free JS (browser + Node) for goglobal-proxy-routing; labels/remediation are ours. Weights, patterns, thresholds
 * and rounding are kept identical (tests/test_envcheck.py checks parity against upstream outputs).
 * Extension signals (runtime container, WebRTC local IP, exit-IP consistency) are marked ext:true, weight 0, and never change the
 * upstream score. */
(function (root) {
  "use strict";
  var SIGNAL_CONFIG = {
    timezone: { weight: 26, order: 10, source: "browser" }, language: { weight: 20, order: 20, source: "browser" },
    languageVariant: { weight: 12, order: 30, source: "browser" }, chineseFonts: { weight: 16, order: 40, source: "browser" },
    vendorFonts: { weight: 10, order: 50, source: "browser" }, domesticBrowser: { weight: 8, order: 60, source: "browser" },
    domesticDevice: { weight: 6, order: 70, source: "browser" }, locale: { weight: 6, order: 80, source: "browser" },
    timezoneOffset: { weight: 4, order: 90, source: "browser" }, emojiStyle: { weight: 4, order: 100, source: "browser" },
    country: { weight: 20, order: 200, source: "server" }, proxyCountry: { weight: 0, order: 210, source: "server" },
    ipAddress: { weight: 0, order: 220, source: "server" }, browserIpLocation: { weight: 0, order: 230, source: "server" },
    browserIpOrg: { weight: 0, order: 240, source: "server" }, os: { weight: 0, order: 250, source: "browser" }
  };
  var REGION_PROFILES = [
    { code: "cn", countries: ["CN"], timezones: ["Asia/Shanghai", "Asia/Urumqi", "Asia/Chongqing", "Asia/Harbin", "Asia/Kashgar"],
      languages: ["zh-cn", "zh-hans", "zh"], browserPatterns: ["micromessenger", "qqbrowser", "quark", "ucbrowser", "baidu", "miuibrowser", "huaweibrowser", "360"],
      devicePatterns: ["huawei", "honor", "xiaomi", "redmi", "oppo", "vivo", "harmonyos", "realme", "oneplus"],
      weights: { country: 34, timezone: 24, language: 18, browser: 8, device: 8, locale: 8 } },
    { code: "ru", countries: ["RU"], timezones: ["Europe/Moscow", "Europe/Samara", "Asia/Yekaterinburg", "Asia/Novosibirsk", "Asia/Vladivostok"],
      languages: ["ru"], browserPatterns: ["yabrowser", "yandex", "mail.ru"], devicePatterns: ["android", "windows"],
      weights: { country: 38, timezone: 26, language: 22, browser: 8, device: 2, locale: 4 } },
    { code: "ir", countries: ["IR"], timezones: ["Asia/Tehran"], languages: ["fa", "fa-ir"], browserPatterns: [], devicePatterns: [],
      weights: { country: 46, timezone: 28, language: 20, browser: 2, device: 0, locale: 4 } }
  ];
  var CN_TZ = ["Asia/Shanghai", "Asia/Urumqi", "Asia/Chongqing", "Asia/Harbin", "Asia/Kashgar"];
  var NEAR_TZ = ["Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei"];
  var SC_FONTS = ["Microsoft YaHei", "Microsoft JhengHei", "PingFang SC", "Hiragino Sans GB", "STHeiti", "STSong", "SimSun", "SimHei", "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei"];
  var TC_FONTS = ["PingFang TC", "Heiti TC", "Hiragino Sans CNS", "Noto Sans CJK TC", "Source Han Sans TC", "MingLiU", "PMingLiU"];
  var VENDOR_FONTS = ["MiSans", "HarmonyOS Sans", "OPPO Sans", "vivo Sans", "Honor Sans", "Alibaba PuHuiTi", "WPS Fangzheng", "FZLanTingHeiS"];
  var DOMESTIC_BROWSERS = ["micromessenger", "qqbrowser", "mqqbrowser", "quark", "ucbrowser", "ucweb", "baiduboxapp", "baidubrowser", "miuibrowser", "mibrowser", "huaweibrowser", "heytapbrowser", "oppobrowser", "vivobrowser", "360se", "360ee", "qihoobrowser", "sogoumobilebrowser", "2345browser", "lbbrowser"];
  var DOMESTIC_DEVICES = ["harmonyos", "huawei", "honor", "xiaomi", "redmi", "oppo", "vivo", "realme", "oneplus", "miui"];

  function clamp01(x) { return Math.max(0, Math.min(1, x)); }
  function sig(id, value, score, ext) {
    var c = SIGNAL_CONFIG[id], w = c ? c.weight : 0, s = clamp01(score);
    return { id: id, value: value == null || value === "" ? "unknown" : String(value), score: s, weight: ext ? 0 : w,
             contribution: ext ? 0 : Math.round(s * w), source: c ? c.source : "browser", ext: !!ext };
  }
  function matchAny(value, patterns) {
    var lower = value.toLowerCase();
    for (var i = 0; i < patterns.length; i++) if (lower.indexOf(patterns[i].toLowerCase()) >= 0) return patterns[i];
    return null;
  }
  function includesLower(list, value) {
    var v = value.toLowerCase();
    return list.some(function (item) { var i = item.toLowerCase(); return v.indexOf(i) >= 0 || i.indexOf(v) >= 0; });
  }
  function browserName(ua) {
    if (/Edg\//.test(ua)) return "Microsoft Edge"; if (/OPR\//.test(ua)) return "Opera"; if (/YaBrowser/i.test(ua)) return "Yandex Browser";
    if (/Chrome\//.test(ua) && !/Chromium/.test(ua)) return "Chrome"; if (/Safari\//.test(ua) && !/Chrome\//.test(ua)) return "Safari";
    if (/Firefox\//.test(ua)) return "Firefox"; if (/MicroMessenger/i.test(ua)) return "WeChat in-app browser"; return "unknown browser";
  }
  function osName(ua, platform) {
    var p = ua + " " + (platform || "");
    if (/harmonyos/i.test(p)) return "HarmonyOS"; if (/android/i.test(p)) return "Android"; if (/iphone|ipad|ios/i.test(p)) return "iOS";
    if (/mac os|macintosh|macintel/i.test(p)) return "macOS"; if (/windows nt/i.test(p)) return "Windows"; if (/linux/i.test(p)) return "Linux";
    return platform || "unknown system";
  }
  function deviceName(ua, platform) {
    var os = osName(ua, platform);
    if (/iphone/i.test(ua)) return "iPhone / " + os; if (/ipad/i.test(ua)) return "iPad / " + os;
    if (/android/i.test(ua)) return "Android device / " + os; if (/macintosh|mac os|macintel/i.test(ua + " " + (platform || ""))) return "Mac / " + os;
    if (/windows/i.test(ua)) return "Windows PC / " + os; if (/linux/i.test(ua)) return "Linux device / " + os; return os;
  }

  /* snapshot: {languages[], timezone, locale, userAgent, platform, brands, offsetHours, fonts: [names detected], country?,
               ext?: {webdriver, webview, headless, electron, webrtcLocalIps[], exitIp, exitCountry}} */
  function collectSignals(snap) {
    var languages = snap.languages || [], tz = snap.timezone || null, locale = snap.locale || null, ua = snap.userAgent || "";
    var uaLower = ua.toLowerCase(), platform = snap.platform || undefined, brands = snap.brands || "", fonts = snap.fonts || [];
    var has = function (f) { return fonts.indexOf(f) >= 0; };
    var sc = SC_FONTS.filter(has), tc = TC_FONTS.filter(has), vendor = VENDOR_FONTS.filter(has);
    var domBrowser = matchAny(uaLower + " " + brands.toLowerCase(), DOMESTIC_BROWSERS);
    var domDevice = matchAny(uaLower + " " + (platform || ""), DOMESTIC_DEVICES);
    var variant = languages.some(function (l) { return /zh-(tw|hk|mo)|zh-hant/i.test(l); }) ? "Traditional Chinese"
      : languages.some(function (l) { return /zh-cn|zh-sg|zh-hans|zh/i.test(l); }) ? "Simplified Chinese" : null;
    var offset = snap.offsetHours;
    var tzScore = CN_TZ.indexOf(tz || "") >= 0 ? 1 : NEAR_TZ.indexOf(tz || "") >= 0 ? 0.6 : 0;
    var langScore = languages.some(function (l) { return /^zh-cn|zh-hans|^zh$/i.test(l); }) ? 1 : languages.some(function (l) { return /^zh/i.test(l); }) ? 0.5 : 0;
    var locScore = /zh-cn|zh-hans|^zh$/i.test(locale || "") ? 1 : /^zh/i.test(locale || "") ? 0.5 : 0;
    var fontScore = sc.length ? Math.min(1, 0.75 + 0.08 * sc.length) : tc.length ? 0.5 : 0;
    var vendorScore = vendor.length >= 2 ? 1 : vendor.length === 1 ? 0.8 : 0;
    var devScore = domDevice === "harmonyos" ? 1 : domDevice ? 0.7 : 0;
    var emoji = /iphone|ipad|mac os/i.test(ua) ? "Apple emoji" : /android|harmonyos/i.test(ua) ? "Android / vendor emoji" : /windows/i.test(ua) ? "Windows emoji" : "unknown emoji";
    var emojiScore = /android|harmonyos|windows/i.test(ua) ? 0.4 : /iphone|ipad|mac os/i.test(ua) ? 0.2 : 0;
    var s = [
      sig("timezone", tz, tzScore), sig("language", languages.join(", "), langScore),
      sig("languageVariant", variant || "no Chinese variant", variant ? 1 : 0),
      sig("chineseFonts", sc.length ? "SC fonts: " + sc.join(" / ") : tc.length ? "TC fonts: " + tc.join(" / ") : "none", fontScore),
      sig("vendorFonts", vendor.length ? vendor.join(" / ") : "none", vendorScore),
      sig("domesticBrowser", domBrowser || browserName(ua), domBrowser ? 1 : 0),
      sig("browser", browserName(ua) + " / " + osName(ua, platform), 0),
      sig("domesticDevice", domDevice || "none", devScore),
      sig("device", deviceName(ua, platform), 0), sig("os", osName(ua, platform), 0),
      sig("locale", locale, locScore),
      sig("timezoneOffset", "UTC" + (offset >= 0 ? "+" : "") + offset, offset === 8 ? 0.7 : 0),
      sig("emojiStyle", emoji, emojiScore)
    ];
    return s;
  }

  function scoreProfile(p, input) {
    var ua = (input.userAgent || "").toLowerCase(), langs = (input.languages || []).map(function (l) { return l.toLowerCase(); });
    var parts = {
      country: input.country && p.countries.indexOf(input.country.toUpperCase()) >= 0 ? 1 : 0,
      timezone: input.timezone && p.timezones.indexOf(input.timezone) >= 0 ? 1 : 0,
      language: langs.some(function (l) { return includesLower(p.languages, l); }) ? 1 : 0,
      locale: input.locale && includesLower(p.languages, input.locale) ? 1 : 0,
      browser: p.browserPatterns.some(function (x) { return ua.indexOf(x) >= 0; }) ? 1 : 0,
      device: p.devicePatterns.some(function (x) { return ua.indexOf(x) >= 0; }) ? 0.7 : 0
    };
    var total = 0, sigs = [];
    Object.keys(parts).forEach(function (k) { var w = p.weights[k] || 0; if (w > 0) { var c = Math.round(parts[k] * w); total += c; sigs.push({ id: k, score: parts[k], weight: w, contribution: c }); } });
    return { profile: p, score: Math.min(100, total), signals: sigs };
  }
  function evaluateAccess(input) {
    var scored = REGION_PROFILES.map(function (p) { return scoreProfile(p, input); }).sort(function (a, b) { return b.score - a.score; });
    var best = scored[0] && scored[0].score > 0 ? scored[0] : null;
    return { matchedRegion: best ? best.profile.code : null, score: best ? best.score : 0, signals: best ? best.signals : [] };
  }
  function signalsScore(browserSignals, country) {
    var total = 0;
    browserSignals.forEach(function (s) { if (s.contribution > 0) total += s.contribution; });
    if (country && country.toUpperCase() === "CN") total += SIGNAL_CONFIG.country.weight;   // upstream: server country signal (CN profile)
    return Math.min(100, total);
  }
  function level(score) { return score >= 70 ? "restricted" : score >= 31 ? "high" : score > 0 ? "light" : "supported"; }

  /* goglobal extensions: weight 0, informational; never added to the upstream score */
  function extSignals(snap) {
    var e = snap.ext || {}, out = [];
    var ua = snap.userAgent || "";
    var container = e.webdriver ? "automation (navigator.webdriver)" : /; wv\)|MicroMessenger|XWEB|QQ\/|AlipayClient|DingTalk|Lark|Feishu/i.test(ua) ? "in-app WebView"
      : /HeadlessChrome|PhantomJS/i.test(ua) || e.headless ? "headless" : /Electron\//.test(ua) || e.electron ? "Electron app" : "normal browser";
    out.push({ id: "runtimeContainer", value: container, score: container === "normal browser" ? 0 : 1, weight: 0, contribution: 0, source: "browser", ext: true });
    var ips = e.webrtcLocalIps || [];
    out.push({ id: "webrtcLocalIp", value: ips.length ? ips.join(", ") : "only mDNS / none", score: ips.length ? 1 : 0, weight: 0, contribution: 0, source: "browser", ext: true });
    if (e.exitCountry) {
      var tz = snap.timezone || "", conflicts = [];
      if (e.exitCountry !== "CN" && CN_TZ.indexOf(tz) >= 0) conflicts.push("exit " + e.exitCountry + " vs timezone " + tz);
      if (e.exitCountry !== "CN" && /zh-cn|zh-hans|^zh$/i.test((snap.languages || [])[0] || "")) conflicts.push("exit " + e.exitCountry + " vs first language " + snap.languages[0]);
      if (e.exitCountry !== "CN" && /zh-cn|zh-hans|^zh$/i.test(snap.locale || "")) conflicts.push("exit " + e.exitCountry + " vs Intl locale " + snap.locale);
      out.push({ id: "regionConsistency", value: conflicts.length ? conflicts.join("; ") : "exit " + e.exitCountry + " consistent with timezone/language/locale",
                 score: conflicts.length ? 1 : 0, weight: 0, contribution: 0, source: "combined", ext: true });
    }
    return out;
  }

  function evaluate(snap) {
    var signals = collectSignals(snap);
    // upstream evaluates the region profile in the browser WITHOUT the country; the exit country enters only via signalsScore
    var region = evaluateAccess({ languages: snap.languages, timezone: snap.timezone, locale: snap.locale, userAgent: snap.userAgent });
    var withExit = evaluateAccess({ languages: snap.languages, timezone: snap.timezone, locale: snap.locale, userAgent: snap.userAgent, country: snap.country });
    var raw = signalsScore(signals, snap.country);
    return { engine: "CheckCC v1.1.1 rules (MIT, yacuo/CheckCC)", rawScore: raw, level: level(raw), matchedRegion: region.matchedRegion,
             regionScore: region.score, regionScoreWithExit: withExit.score, signals: signals.concat(extSignals(snap)) };
  }

  var api = { evaluate: evaluate, collectSignals: collectSignals, evaluateAccess: evaluateAccess, signalsScore: signalsScore, level: level,
              SC_FONTS: SC_FONTS, TC_FONTS: TC_FONTS, VENDOR_FONTS: VENDOR_FONTS, SIGNAL_CONFIG: SIGNAL_CONFIG, REGION_PROFILES: REGION_PROFILES };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.EnvCheckEngine = api;
})(typeof self !== "undefined" ? self : typeof globalThis !== "undefined" ? globalThis : this);
