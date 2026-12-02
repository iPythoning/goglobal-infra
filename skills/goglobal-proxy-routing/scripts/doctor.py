#!/usr/bin/env python3
"""Item-by-item troubleshooting (macOS / Linux / Windows; no bash or curl needed). doctor.sh is a thin wrapper.
Default never sends traffic through the residential path; --include-residential sends ONE ipinfo request through it.

  doctor.py [--include-residential] [--proxy http://127.0.0.1:7890] [--profile P] [--client-config C] [--answers A]
            [--controller http://127.0.0.1:9090] [--rp-mirror https://<cfg-hub host>/rp/]
Env (same as the old doctor.sh): PROXY MIHOMO_BIN PROFILE CLIENT_CONFIG RES_GROUP RESIDENTIAL_EXIT_IP CHATGPT_EXPECTED_IP
     ANTHROPIC_BASE_URL CONTROLLER CONTROLLER_SECRET (never printed). Exit 1 if any [FAIL].
--profile + --client-config: the client's RUNNING config is compared with the profile for the keys a client may
  override (FlClash 0.9.0+: "picked keys apply to every profile" — DNS / NTP / sniffer / TUN / find-process-mode).
  Only key names are reported, never values.
--controller: mihomo external-controller (read-only GETs): rule-provider download status (/providers/rules) and
  empty groups (/proxies: no members => COMPATIBLE/REJECT).
--rp-mirror: the cfg-hub /rp/ rule-provider mirror (status.json): last good refresh < 36 h, fetch errors, lists held
  for review (AI/payment lists wait for simulation + promote) for more than 7 days.
"""
import argparse, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netkit  # noqa: E402
import platform_regions as PR  # noqa: E402

PROXY_ENV = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")


class Report:
    def __init__(self, out=print): self.out, self.fails = out, 0
    def ok(self, m): self.out(f"  [OK]  {m}")
    def bad(self, m): self.fails += 1; self.out(f"  [FAIL] {m}")
    def info(self, m): self.out(f"  [..]  {m}")
    def warn(self, m): self.out(f"  [WARN] {m}")
    def head(self, m): self.out(m)


def system_proxy_state():
    """Returns (enabled: bool|None, detail). None = unknown on this OS."""
    try:
        if sys.platform == "darwin":
            out = subprocess.run(["scutil", "--proxy"], capture_output=True, text=True, timeout=5).stdout
            on = any(re.search(rf"{k}Enable\s*:\s*1", out) for k in ("HTTP", "HTTPS", "SOCKS"))
            return on, "macOS network proxy (scutil --proxy)"
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
                return bool(winreg.QueryValueEx(k, "ProxyEnable")[0]), "Windows Internet Settings ProxyEnable"
    except (OSError, subprocess.SubprocessError, ImportError):
        pass
    return None, "unknown on this OS"


def check_profile(r, text, res_group):
    if re.search(r"(?m)^  fallback:", text): r.bad("dns.fallback present")
    else: r.ok("no dns.fallback")
    r.ok("respect-rules") if "respect-rules: true" in text else r.bad("dns.respect-rules not true")
    r.ok("LinkedIn rule present") if re.search(r"(?m)^- DOMAIN-SUFFIX,linkedin\.com,", text) else r.bad("no LinkedIn rule")
    m = re.search(r"(?ms)^tun:\n((?:  .*\n)+)", text)
    if not m or "enable: true" not in m.group(1): r.warn("profile has no enabled tun: block — rely on the client's TUN toggle")
    elif "any:53" not in m.group(1): r.bad("tun without dns-hijack any:53")
    else: r.ok("tun block with dns-hijack")


def check_client_config(r, text, res_group):
    r.ok("client running config contains the residential group (profile was reapplied)") if res_group in text \
        else r.bad("client running config has no residential group — the new profile has NOT been reapplied")
    r.bad("client is in Global mode (rules bypassed)") if re.search(r'mode:\s*"?global', text, re.I) else r.ok("not in Global mode")


# keys a client can override on top of the subscription (FlClash 0.9.0 覆写 / Clash Verge Rev 全局扩展)
STRICT_OVERRIDE_KEYS = [("dns", "enable"), ("dns", "nameserver"), ("dns", "nameserver-policy"), ("dns", "fallback"),
                        ("dns", "respect-rules"), ("dns", "proxy-server-nameserver"), ("dns", "direct-nameserver"),
                        ("dns", "enhanced-mode"), ("dns", "ipv6"), ("find-process-mode",), ("geodata-mode",)]
SOFT_OVERRIDE_KEYS = [("dns", "fake-ip-filter"), ("sniffer", "enable"), ("sniffer", "sniff"), ("tun", "dns-hijack"),
                      ("ntp", "enable")]


def _get(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d: return "<absent>"
        d = d[k]
    return d


def check_client_overrides(r, profile_text, client_text):
    """Compare the client's running config with the profile; report differing KEY NAMES only (values may be private)."""
    try:
        import yaml
        p, c = yaml.safe_load(profile_text) or {}, yaml.safe_load(client_text) or {}
    except Exception as e:  # noqa: BLE001
        r.warn(f"could not parse profile/client config for the override check ({type(e).__name__})"); return
    bad = [".".join(k) for k in STRICT_OVERRIDE_KEYS if _get(p, k) != "<absent>" and _get(p, k) != _get(c, k)]
    soft = [".".join(k) for k in SOFT_OVERRIDE_KEYS if _get(p, k) != "<absent>" and _get(p, k) != _get(c, k)]
    if bad:
        r.bad("client overrides profile keys: " + ", ".join(bad) + " — FlClash 0.9.0: 覆写 → un-pick DNS / 查找进程 overrides "
              "(they now apply to every profile); a DNS override can leak foreign names to CN resolvers")
    else: r.ok("client keeps the profile's DNS / find-process-mode settings (no override)")
    if soft: r.warn("client differs from profile on: " + ", ".join(soft) + " (sniffer / TUN / NTP / fake-ip-filter override?)")
    fpm = _get(c, ("find-process-mode",))
    if fpm in ("off", "<absent>"): r.warn("find-process-mode is off in the running config — PROCESS-NAME rules (direct-apps) cannot match; FlClash 覆写 → 基础 → 查找进程")


def check_rp_mirror(r, base, fetch=netkit.fetch, now=None):
    """The cfg-hub /rp/ mirror is a single point of failure for rule-provider updates: watch its status.json."""
    import json, time
    now = now or time.time()
    st, _, body, _ = fetch(base.rstrip("/") + "/status.json")
    if st != 200: r.bad(f"rule-provider mirror status unreachable (HTTP {st}) — clients keep their cached lists; check the cfg-hub Worker"); return
    try: d = json.loads(body)
    except ValueError: r.bad("rule-provider mirror status is not JSON"); return
    age = now - (d.get("last_ok") or 0) / 1000
    r.ok(f"mirror refreshed OK {age / 3600:.1f} h ago ({d.get('pinned')}/{d.get('sources')} lists pinned)") if age < 36 * 3600 \
        else r.bad(f"mirror has not refreshed successfully for {age / 3600:.0f} h (cron trigger / upstream?)")
    if d.get("errors"): r.warn(f"mirror fetch errors in the last run: {'; '.join(d['errors'][:5])}")
    old = [n for n, c in (d.get("candidates") or {}).items() if now - (c.get("at") or 0) / 1000 > 7 * 86400]
    if old: r.warn(f"upstream changes held for review > 7 days: {', '.join(sorted(old))} — run ruleset_snapshot.py on ?v=candidate, then POST /api/rp/promote")
    elif d.get("candidates"): r.info(f"held for review: {', '.join(sorted(d['candidates']))}")


def check_controller(r, base, secret=None, fetch=netkit.fetch, now=None):
    """Read-only GETs against the mihomo external-controller."""
    import json, time
    h = {"Authorization": f"Bearer {secret}"} if secret else {}
    st, _, body, _ = fetch(base.rstrip("/") + "/providers/rules", headers=h, direct=True)
    if st != 200: r.warn(f"controller /providers/rules unreachable (status {st}) — set --controller / CONTROLLER_SECRET"); return
    try: provs = (json.loads(body) or {}).get("providers") or {}
    except ValueError: r.warn("controller /providers/rules: not JSON"); return
    now = now or time.time(); empty, stale = [], []
    for name, pv in provs.items():
        if not pv.get("ruleCount"): empty.append(name)
        ts = str(pv.get("updatedAt") or "")
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", ts)
        if m:
            import calendar
            t = calendar.timegm(tuple(int(x) for x in m.groups()) + (0, 0, 0, 0))
            if now - t > 3 * 86400: stale.append(name)
    r.bad(f"rule-providers with 0 rules (download failed?): {', '.join(sorted(empty))}") if empty else r.ok(f"{len(provs)} rule-providers loaded")
    if stale: r.warn(f"rule-providers not updated for >3 days: {', '.join(sorted(stale))}")
    st, _, body, _ = fetch(base.rstrip("/") + "/proxies", headers=h, direct=True)
    if st != 200: r.warn(f"controller /proxies unreachable (status {st})"); return
    try: px = (json.loads(body) or {}).get("proxies") or {}
    except ValueError: r.warn("controller /proxies: not JSON"); return
    groups = {n: g for n, g in px.items() if isinstance(g, dict) and "all" in g and n != "GLOBAL"}
    # verified on mihomo v1.19.32: an empty group lists all == ["REJECT"] with empty-fallback: REJECT, ["COMPATIBLE"] without
    emp = sorted(n for n, g in groups.items() if list(g.get("all") or []) in ([], ["REJECT"], ["COMPATIBLE"]))
    r.bad(f"empty groups (no usable members; with empty-fallback: REJECT they reject, otherwise COMPATIBLE = DIRECT): {', '.join(emp)}") \
        if emp else r.ok(f"{len(groups)} groups, none empty")


def run(a, env=os.environ, fetch=netkit.fetch, out=print):
    r = Report(out); P = a.proxy
    C = lambda url, **kw: fetch(url, proxy=P, **kw)   # noqa: E731
    res_group = env.get("RES_GROUP") or a.res_group
    r.head("A. client & core")
    if env.get("MIHOMO_BIN"):
        import mihomo_core
        line = mihomo_core.version_line(env["MIHOMO_BIN"]); r.info(line)
        m = re.search(r"go(\d+)\.(\d+)", line)
        r.ok("go1.26+ core") if m and (int(m.group(1)), int(m.group(2))) >= (1, 26) else r.bad("core older than go1.26 — Reality+X25519MLKEM768 fails")
    on, detail = system_proxy_state()
    if on is None: r.info(f"system proxy: {detail}")
    elif on: r.warn(f"System Proxy is ON ({detail}) — recommended: TUN ON + System Proxy OFF (apps ignoring proxy settings bypass rules; proxy settings are detectable)")
    else: r.ok(f"System Proxy off ({detail})")
    envp = [k for k in PROXY_ENV if env.get(k)]
    if envp: r.warn(f"proxy env vars set ({', '.join(envp)}) — with TUN they are unnecessary; IPPure-style checks flag proxy env for Claude Code")
    else: r.ok("no proxy env vars")
    r.head("B. proxy port")
    st = C("https://www.gstatic.com/generate_204")[0]
    r.ok("mixed port works") if st == 204 else r.bad(f"mixed port {P} not working (status {st})")
    r.head("B2. TUN path (direct request, no proxy settings)")
    t = _trace(fetch, direct=True)
    if not t: r.warn("direct request failed — TUN off and no direct route?")
    elif t.get("loc") in ("CN",): r.warn(f"direct traffic exits in CN (ip {t.get('ip')}) — TUN is OFF (or this host is DIRECT by rule)")
    else: r.ok(f"apps without proxy settings exit at {t.get('loc')} (not CN) — TUN is on, or this machine is outside mainland China")
    r.head("C. config")
    prof = a.profile or env.get("PROFILE")
    if prof and Path(prof).is_file(): check_profile(r, Path(prof).read_text(encoding="utf-8"), res_group)
    else: r.info("set --profile to check the generated profile")
    cc = a.client_config or env.get("CLIENT_CONFIG")
    if cc and Path(cc).is_file():
        ctext = Path(cc).read_text(encoding="utf-8", errors="replace")
        check_client_config(r, ctext, res_group)
        if prof and Path(prof).is_file(): check_client_overrides(r, Path(prof).read_text(encoding="utf-8"), ctext)
        else: r.info("add --profile to compare the running config with the profile (client override check)")
    rpm = getattr(a, "rp_mirror", None) or env.get("RP_MIRROR")
    if rpm:
        r.head("C3. rule-provider mirror (/rp/)")
        check_rp_mirror(r, rpm, fetch=fetch)
    ctl = getattr(a, "controller", None) or env.get("CONTROLLER")
    if ctl:
        r.head("C2. controller (rule-providers / empty groups)")
        check_controller(r, ctl, env.get("CONTROLLER_SECRET"), fetch=fetch)
    r.head("D. ChatGPT (fixed VPS IP)")
    t = _trace(fetch, url="https://chatgpt.com/cdn-cgi/trace", proxy=P); r.info(f"ip={t.get('ip')} loc={t.get('loc')}")
    exp = env.get("CHATGPT_EXPECTED_IP")
    if exp and t: r.ok("expected") if t.get("ip") == exp else r.bad("unexpected ChatGPT exit")
    if t.get("loc") in PR.disallow("chatgpt")[0]: r.bad(f"ChatGPT exits in {t.get('loc')} (not on OpenAI's supported list — references/platform-regions.md)")
    r.head("E. TikTok (must not be HK/IN/CN; region should match your account)")
    st, _, body, _ = C("https://www.tiktok.com/explore")
    if "discontinued operating TikTok in Hong Kong" in body: r.bad("TikTok exiting via Hong Kong")
    else:
        m = re.search(r'"region":"([A-Z]{2})"', body); r.info(f"region={m.group(1) if m else '?'} (status {st})")
        if m and m.group(1) in PR.disallow("social")[0]: r.warn(f"TikTok sees region {m.group(1)} — unavailable/blocked there (references/platform-regions.md)")
    r.head("F. Netflix region")
    st, h, _, _ = C("https://www.netflix.com/title/70143836", follow=False)
    r.info(f"{st} {h.get('Location', '')}  (301 to /xx/ = region xx, 200 = US, 404 = not unlocked)")
    r.head("G. YouTube / Google reachable")
    r.ok("youtube") if C("https://www.youtube.com/")[0] == 200 else r.bad("youtube")
    r.head("H. CN direct")
    st = fetch("https://www.baidu.com", timeout=6, follow=False, direct=True)[0]
    r.ok("baidu direct") if 200 <= st < 400 else r.bad("baidu")
    r.head("I. Claude Code (TUN recommended; no base-URL relay by default)")
    base = env.get("ANTHROPIC_BASE_URL")
    if base:
        hp = re.sub(r"^[a-z]+://", "", base).split("/")[0]
        r.warn("ANTHROPIC_BASE_URL is set — relays/base-URL overrides are flagged by IPPure-style detection; prefer TUN (troubleshooting #15)")
        if hp.startswith(("127.0.0.1:", "localhost:")):
            port = hp.rsplit(":", 1)[1]
            r.ok(f"local gateway on :{port} listening") if netkit.port_listening(port) else r.bad(f"ECONNREFUSED cause: nothing listens on :{port}")
        else: r.info(f"remote base url {hp}")
    else: r.ok("ANTHROPIC_BASE_URL not set")
    if a.include_residential:
        r.head("J. residential exit (sends ONE request through the residential group via the ipinfo rule)")
        st, _, ip, _ = C("https://ipinfo.io/ip"); ip = ip.strip(); r.info(f"ipinfo via residential rule = {ip}")
        exp = env.get("RESIDENTIAL_EXIT_IP")
        if exp: r.ok("residential path exits at the residential IP") if ip == exp else r.bad("residential mismatch")
        st, h, _, _ = C("https://www.linkedin.com/", follow=False)
        r.bad("LinkedIn redirects to linkedin.cn") if "linkedin.cn" in h.get("Location", "") else r.ok("LinkedIn not redirected to .cn")
    else:
        r.head("J. residential checks skipped (add --include-residential)")
    return 1 if r.fails else 0


def _trace(fetch, url="https://www.cloudflare.com/cdn-cgi/trace", **kw):
    st, _, body, _ = fetch(url, **kw)
    return dict(l.split("=", 1) for l in body.splitlines() if "=" in l) if st == 200 else {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--include-residential", action="store_true")
    ap.add_argument("--proxy", default=os.environ.get("PROXY", "http://127.0.0.1:7890"))
    ap.add_argument("--profile"); ap.add_argument("--client-config"); ap.add_argument("--res-group", default="🏠 美国住宅")
    ap.add_argument("--rp-mirror", help="cfg-hub rule-provider mirror base, e.g. https://<host>/rp/ (checks status.json)")
    ap.add_argument("--controller", help="mihomo external-controller, e.g. http://127.0.0.1:9090 (secret: CONTROLLER_SECRET env)")
    a = ap.parse_args(argv)
    try: sys.stdout.reconfigure(line_buffering=True, encoding="utf-8")
    except (AttributeError, ValueError): pass
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
