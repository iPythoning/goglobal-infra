/* goglobal envcheck page logic. Snapshot collection mirrors CheckCC v1.1.1 collectBrowserEnvironment/hasFont
 * (https://github.com/yacuo/check-cc.git, Copyright (c) 2026 yacuo / CheckCC, MIT License — THIRD_PARTY/check-cc-LICENSE).
 * Extensions (runtime container, WebRTC host candidates, exit consistency, IP metrics) are ours. No third-party scripts. */
(function () {
  "use strict";
  var E = window.EnvCheckEngine;
  var REMEDIATION = {
    timezone: "Switch the OS timezone to Asia/Singapore (same UTC+8) or your exit IP's zone; restart the browser.",
    language: "Move English (United States) to the top of the browser language list (chrome://settings/languages).",
    languageVariant: "Any zh-* entry counts; remove Chinese from the browser language list if you can, or keep it last.",
    chineseFonts: "Partly fixable: built-in macOS/Windows CJK fonts stay; disable add-on Chinese fonts you do not need.",
    vendorFonts: "Disable vendor fonts (MiSans, HarmonyOS Sans, Alibaba PuHuiTi, WPS/FZ fonts) in Font Book / Settings → Fonts if unused.",
    domesticBrowser: "Use Chrome / Edge / Safari / Firefox for Claude, not WeChat/QQ/UC/Quark/360/Huawei browsers.",
    domesticDevice: "Use a non-domestic-brand device or a desktop browser for Claude (not fixable by settings).",
    locale: "Intl locale follows the browser UI language / OS region: set the browser UI to English and the OS region to US/Singapore.",
    timezoneOffset: "UTC+8 itself is weak; changing to Asia/Singapore keeps +8 (residual). Only a non-+8 zone removes it.",
    emojiStyle: "Residual: derived from the OS in the user agent; not fixable by settings.",
    country: "The page sees a CN exit: TUN on, select the residential line, make sure the check site routes via 🏠 美国住宅.",
    runtimeContainer: "Open Claude in a normal browser window, not an in-app WebView / automation / headless browser.",
    webrtcLocalIp: "Set WebRtcIPHandlingPolicy=default_public_interface_only (acceptance.py --fix) or Firefox media.peerconnection.ice.default_address_only.",
    exitTimezoneMatch: "Informational: set the OS timezone to the exit IP's zone, or Asia/Singapore if you keep UTC+8 working hours.",
    regionConsistency: "Make timezone, first browser language and Intl locale consistent with the exit country (see the items above)."
  };
  var ALL_FONTS = E.SC_FONTS.concat(E.TC_FONTS, E.VENDOR_FONTS);
  function hasFont(font) {                       // identical method to upstream hasFont()
    var c = document.createElement("canvas").getContext("2d"); if (!c) return false;
    var text = "\u4e2d\u6587\u5b57\u4f53\u68c0\u6d4bABCabc012";
    return ["monospace", "sans-serif", "serif"].some(function (base) {
      c.font = "72px " + base; var w = c.measureText(text).width;
      c.font = '72px "' + font + '", ' + base; return Math.abs(c.measureText(text).width - w) > 0.5;
    });
  }
  function snapshot() {
    var nav = navigator, uad = nav.userAgentData || {}, ro = Intl.DateTimeFormat().resolvedOptions();
    return {
      languages: nav.languages && nav.languages.length ? Array.prototype.slice.call(nav.languages) : [nav.language].filter(Boolean),
      timezone: ro.timeZone || null, locale: ro.locale || null, userAgent: nav.userAgent, platform: uad.platform,
      brands: (uad.brands || []).map(function (b) { return b.brand; }).join(" / ") || "",
      offsetHours: -new Date().getTimezoneOffset() / 60, fonts: ALL_FONTS.filter(hasFont),
      ext: { webdriver: !!nav.webdriver, headless: /HeadlessChrome/.test(nav.userAgent),
             electron: /Electron\//.test(nav.userAgent), hardwareConcurrency: nav.hardwareConcurrency || null, doNotTrack: nav.doNotTrack || null,
             screen: screen.width + "x" + screen.height, numberFormat: (1234567.89).toLocaleString(), dateFormat: new Date(0).toLocaleDateString() }
    };
  }
  function withTimeout(p, ms) { return Promise.race([p, new Promise(function (_, r) { setTimeout(function () { r(new Error("timeout")); }, ms); })]); }
  function webrtcIps() {
    return new Promise(function (resolve) {
      var ips = {}, pc;
      try { pc = new RTCPeerConnection({ iceServers: [] }); } catch (e) { return resolve([]); }
      pc.createDataChannel("x");
      pc.onicecandidate = function (ev) {
        if (!ev.candidate) { pc.close(); return resolve(Object.keys(ips)); }
        var m = / ([0-9a-f.:]+) \d+ typ host/i.exec(ev.candidate.candidate || "");
        if (m && !/\.local$/.test(m[1])) ips[m[1]] = 1;
      };
      pc.createOffer().then(function (o) { return pc.setLocalDescription(o); }).catch(function () { resolve([]); });
      setTimeout(function () { try { pc.close(); } catch (e) {} resolve(Object.keys(ips)); }, 2500);
    });
  }
  function trace(url) {
    return withTimeout(fetch(url, { cache: "no-store", credentials: "omit" }).then(function (r) { return r.text(); }), 6000).then(function (t) {
      var o = {}; t.split("\n").forEach(function (l) { var i = l.indexOf("="); if (i > 0) o[l.slice(0, i)] = l.slice(i + 1); });
      return { ip: o.ip, country: o.loc, colo: o.colo, source: url };
    });
  }
  function ipinfo(url) {
    return withTimeout(fetch(url, { cache: "no-store", credentials: "omit" }).then(function (r) { return r.json(); }), 6000).then(function (j) {
      return { ip: j.ip, country: j.country, region: j.region, city: j.city, org: j.org, loc: j.loc, timezone: j.timezone, source: url };
    });
  }
  function settle(p) { return p.then(function (v) { return v; }, function (e) { return { error: String(e && e.message || e) }; }); }
  function td(tr, text) { var c = document.createElement("td"); c.textContent = text; tr.appendChild(c); return c; }
  function render(res, exits) {
    document.getElementById("score").textContent = res.rawScore;
    var lv = document.getElementById("level"); lv.textContent = res.level; lv.className = "lvl " + res.level;
    document.getElementById("region").textContent = "region profile: " + (res.matchedRegion || "none") + " (" + res.regionScore + ")";
    var tb = document.querySelector("#t tbody"); tb.innerHTML = "";
    res.signals.forEach(function (s) {
      var tr = document.createElement("tr"); if (s.contribution > 0 || (s.ext && s.score > 0)) tr.className = "hit"; else if (s.ext) tr.className = "ext";
      td(tr, s.id + (s.ext ? " (ext)" : "")); td(tr, s.value); td(tr, s.ext ? (s.score ? "flag" : "ok") : s.score + " × " + s.weight + " = " + s.contribution);
      td(tr, (s.contribution > 0 || (s.ext && s.score > 0)) ? (REMEDIATION[s.id] || "") : ""); tb.appendChild(tr);
    });
    var ib = document.querySelector("#ip tbody"); ib.innerHTML = "";
    Object.keys(exits).forEach(function (k) {
      var v = exits[k]; var tr = document.createElement("tr"); td(tr, k);
      td(tr, v.error ? "error: " + v.error : [v.ip, v.country, v.city, v.org, v.timezone, v.colo].filter(Boolean).join(" · ")); ib.appendChild(tr);
    });
  }
  function post(payload) {
    var q = new URLSearchParams(location.search), token = q.get("token") || "";
    if (location.hostname !== "127.0.0.1" && location.hostname !== "localhost") return Promise.resolve("not served by acceptance.py (opened as a file) — results stay in this page");
    return fetch("/report?token=" + encodeURIComponent(token), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
      .then(function (r) { return r.ok ? "results sent to acceptance.py — you can close this tab" : "acceptance.py rejected the report (HTTP " + r.status + ")"; });
  }
  var snap = snapshot();
  Promise.all([settle(trace("https://claude.ai/cdn-cgi/trace")), settle(ipinfo("https://ipinfo.io/json")), settle(ipinfo("https://v6.ipinfo.io/json")), webrtcIps()])
    .then(function (r) {
      var exits = { "claude.ai trace": r[0], "ipinfo (IPv4/any)": r[1], "ipinfo (IPv6)": r[2] };
      var country = (r[0] && r[0].country) || (r[1] && r[1].country) || null;
      snap.country = country; snap.ext.webrtcLocalIps = r[3]; snap.ext.exitCountry = country;
      var res = E.evaluate(snap);
      if (r[1] && r[1].timezone && snap.timezone && r[1].timezone.split("/")[0] !== snap.timezone.split("/")[0])   // different continent only
        res.signals.push({ id: "exitTimezoneMatch", value: "exit IP zone " + r[1].timezone + " vs browser " + snap.timezone, score: 0.5, weight: 0, contribution: 0, source: "combined", ext: true });
      render(res, exits);
      return post({ snapshot: snap, result: res, exits: exits, generated: new Date().toISOString() });
    })
    .then(function (msg) { document.getElementById("status").textContent = msg; },
          function (e) { document.getElementById("status").textContent = "error: " + e; });
})();
