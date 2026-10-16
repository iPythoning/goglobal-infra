#!/usr/bin/env python3
"""S8 acceptance against the IPPure Claude standard (https://ippure.com/claude.html), with the CheckCC v1.1.1 signal set
(https://github.com/yacuo/check-cc.git — Copyright (c) 2026 yacuo / CheckCC, MIT, see THIRD_PARTY/check-cc-LICENSE) ported in.
Cross-platform, stdlib only.

  acceptance.py [run] [--report-only | --fix] [--quick] [--expected-ip IP] [--profile P] [--out-dir D] [--show-ips] [--json]
  acceptance.py envcheck [--no-open] [--timeout S] [--report R]   # serve the bundled check page on 127.0.0.1, merge its results
  acceptance.py browser-guide            # local envcheck page + ippure.com/claude.html + checkcc.org (computer-use agent or a human)
  acceptance.py record [--page ippure|checkcc] --score N [--item name=status ...] [--note TEXT] [--report R]   # store what a page showed

Default is --report-only: reads settings and makes a few HTTPS requests; changes NOTHING and asks nothing.
--fix: for items that have a safe local fix, shows the exact change and applies it only after you type y.
Each item: pass / warn / fail / info / skip + exact remediation. Report (JSON + Markdown, private, 0600) goes to
~/.config/goglobal-proxy/reports/ (or --out-dir). Console output masks IPs unless --show-ips; the private report keeps them.
Pass bar: every network + config item green. Environment / browser items lower the IPPure score; some are only partly
fixable (system fonts). Nothing here can promise an account will not be banned.
Exit: 0 = network/config green, 1 = a network/config item failed, 2 = usage error.
"""
import argparse, datetime as dt, glob, json, os, re, secrets as _sec, socket, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netkit  # noqa: E402

CN_TZ = {"Asia/Shanghai", "Asia/Urumqi", "Asia/Chongqing", "Asia/Chungking", "Asia/Harbin", "Asia/Kashgar", "PRC"}
NEAR_TZ = {"Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei", "Hongkong", "ROC"}
WIN_TZ = {"China Standard Time": "Asia/Shanghai", "Taipei Standard Time": "Asia/Taipei", "Singapore Standard Time": "Asia/Singapore"}
SUGGEST_TZ = "Asia/Singapore"
BLOCKED_LOC = {"CN", "HK", "MO", "RU", "IR", "KP", "SY", "CU", "BY"}
EXIT_URLS = [("claude.ai", "https://claude.ai/cdn-cgi/trace"), ("claude.com", "https://claude.com/cdn-cgi/trace"),
             ("api.anthropic.com", "https://api.anthropic.com/cdn-cgi/trace")]
# hosts the IPPure Claude page itself talks to (read from its public JS, 2026-10-16); they must leave via the residential group
IPPURE_HOSTS = ["ippure.com", "api.ippure.com", "api.123169.xyz", "cf.999831.xyz", "x.dns4.browserleaks.net", "x.u.fastly-analytics.com",
                "x.ipv4.surfsharkdns.com", "myip.ipip.net", "ipinfo.io", "ipapi.co", "stun.l.google.com", "stun.cloudflare.com",
                "stun.chat.bilibili.com", "stun.hitv.com", "stun.miwifi.com",
                # checkcc.org (CheckCC live site) and its lookups, plus the bundled envcheck page's exit lookups
                "checkcc.org", "api.checkcc.org", "ping0.cc", "api.qrserver.com", "www.anthropic.com", "v6.ipinfo.io"]
CLAUDE_HOSTS = ["claude.ai", "claude.com", "api.anthropic.com", "statsig.anthropic.com"]
CN_RESOLVERS = {"223.5.5.5", "223.6.6.6", "119.29.29.29", "182.254.116.116", "114.114.114.114", "114.114.115.115", "180.76.76.76",
                "1.2.4.8", "210.2.4.8", "117.50.10.10", "101.226.4.6", "218.30.118.6", "123.125.81.6", "140.207.198.6", "119.28.28.28"}
PROXY_VARS = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")
RC_FILES = [".zshrc", ".zprofile", ".zshenv", ".bashrc", ".bash_profile", ".profile", ".config/fish/config.fish",
            "Documents/PowerShell/Microsoft.PowerShell_profile.ps1", "Documents/WindowsPowerShell/Microsoft.PowerShell_profile.ps1"]
RC_PROXY = re.compile(r"(?i)^\s*(?:export\s+|set\s+-gx\s+|\$env:)?(https?_proxy|all_proxy)\s*[= ]")
RC_TZ = re.compile(r"^\s*(?:export\s+|set\s+-gx\s+|\$env:)?TZ\s*[= ]\s*['\"]?(\S+?)['\"]?\s*$")
RC_BASE = re.compile(r"^\s*(?:export\s+|set\s+-gx\s+|\$env:)?ANTHROPIC_BASE_URL\s*[= ]")
# fonts the IPPure page probes; macOS ships the second group on every Mac worldwide (cannot / should not be removed)
FONT_ADDON = {"Microsoft YaHei": r"msyh|microsoft ?yahei", "SimSun/NSimSun": r"simsun", "SimHei": r"simhei", "KaiTi": r"simkai|kaiti",
              "FangSong": r"simfang|fangsong", "DengXian (等线)": r"deng(b|l)?\.ttf|dengxian", "Source Han Sans CN/SC": r"sourcehansans.*(cn|sc)",
              "Noto Sans/Serif CJK SC": r"noto(sans|serif)cjk.*sc|notosanssc|notoserifsc", "WenQuanYi": r"wqy|wenquanyi",
              "HarmonyOS Sans (鸿蒙)": r"harmonyos", "Alibaba PuHuiTi (阿里普惠体)": r"alibaba.?puhui", "MiSans": r"misans",
              "OPPOSans": r"opposans", "FounderType (方正)": r"^fz|方正"}
FONT_SYSTEM_MAC = {"PingFang SC": r"pingfang", "Hiragino Sans GB": r"hiragino sans gb", "STHeiti": r"stheiti", "Songti SC / STSong": r"songti|stsong"}
WEBRTC_GOOD = {"default_public_interface_only", "disable_non_proxied_udp"}


class Item(dict):
    pass


def item(id_, cat, title, status, detail="", fix="", action=None):
    return Item(id=id_, category=cat, title=title, status=status, detail=detail, fix=fix, action=action)


class Ctx:
    """Everything that touches the machine, injectable for tests."""
    def __init__(self, env=None, home=None, platform=None, fetch=None, cmd=None, resolve=None, inp=None):
        self.env = dict(os.environ if env is None else env)
        self.home = Path(home or Path.home())
        self.platform = platform or sys.platform
        self.fetch = fetch or netkit.fetch
        self.cmd = cmd or _cmd
        self.resolve = resolve or _resolve
        self.inp = inp or input


def _cmd(args, timeout=8):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _resolve(host):
    try:
        return socket.gethostbyname(host)
    except OSError:
        return ""


def mask(ip, show=False):
    if show or not ip: return ip or "?"
    if ":" in ip: return ip.split(":")[0] + ":…"
    p = ip.split(".")
    return ".".join(p[:2] + ["*", "*"]) if len(p) == 4 else "…"


def trace(ctx, url, **kw):
    st, _, body, _ = ctx.fetch(url, timeout=12, **kw)
    if st != 200: return {}
    return dict(l.split("=", 1) for l in body.splitlines() if "=" in l)


def read_text(p):
    try: return Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError: return None


# ---------------------------------------------------------------- network
def check_exits(ctx, expected, show):
    out, seen = [], {}
    for host, url in EXIT_URLS:
        t = trace(ctx, url, direct=True)                     # system path: TUN if on; ignores *_PROXY on purpose
        if not t:
            out.append(item(f"exit.{host}", "network", f"{host} exit (system path)", "fail", "no /cdn-cgi/trace answer (blocked or timeout)",
                            "Check that the client is running with TUN on, then rerun.")); continue
        ip, loc = t.get("ip", ""), t.get("loc", "")
        seen[host] = ip
        d = f"exit {mask(ip, show)} loc={loc}" + (" warp=on" if t.get("warp") == "on" else "")
        if loc in BLOCKED_LOC:
            out.append(item(f"exit.{host}", "network", f"{host} exit (system path)", "fail", d,
                            f"{host} leaves from an unsupported region. Make sure TUN is on and {host} matches a residential rule "
                            "(doctor.py, troubleshooting #1)."))
        elif expected and ":" in ip and ":" not in expected:
            out.append(item(f"exit.{host}", "network", f"{host} exit (system path)", "fail", d + " — IPv6 path, not the residential IPv4",
                            "IPv6 bypasses the residential group: turn IPv6 off in the OS/router for this machine, or turn on the client's "
                            "IPv6 switch so TUN captures IPv6 too — then rerun."))
        elif expected and ip != expected:
            out.append(item(f"exit.{host}", "network", f"{host} exit (system path)", "fail", d + " ≠ expected residential IP",
                            "Select a residential-exit line in 「🏠 美国住宅」 (select_nodes.py / client UI) and make sure TUN is on; "
                            "if it still differs, run doctor.py --include-residential."))
        elif not expected:
            out.append(item(f"exit.{host}", "network", f"{host} exit (system path)", "warn", d + " (no expected IP given)",
                            "Rerun with --expected-ip <your residential IP> (or RESIDENTIAL_EXIT_IP in values.env) for a real comparison."))
        else:
            out.append(item(f"exit.{host}", "network", f"{host} exit (system path)", "pass", d + " = expected residential IP"))
    def key(ip):  # IPv6 privacy addresses rotate per connection → compare the /48
        return ":".join(ip.split(":")[:3]) if ":" in ip else ip
    if len({key(i) for i in seen.values()}) > 1:
        out.append(item("exit.consistent", "network", "claude.ai / claude.com / API share one exit", "fail",
                        ", ".join(f"{h}={mask(i, show)}" for h, i in seen.items()),
                        "All Claude hosts must hit the same residential group; check rule order (claude.com / anthropic.com rules)."))
    if any(ctx.env.get(v) for v in PROXY_VARS):
        t = trace(ctx, EXIT_URLS[0][1])                     # urllib honours *_PROXY like most CLIs do
        if t and seen.get("claude.ai") and t.get("ip") != seen["claude.ai"]:
            out.append(item("exit.env_path", "network", "CLI path via *_PROXY differs from the system path", "fail",
                            f"via proxy env {mask(t.get('ip', ''), show)} vs system {mask(seen['claude.ai'], show)}",
                            "Remove the proxy environment variables (see env.proxy_vars) so CLIs use TUN."))
    return out


def tun_state(ctx):
    """Returns (up: bool|None, how)."""
    if ctx.platform == "darwin":
        t = ctx.cmd(["ifconfig"])
        blocks = re.split(r"\n(?=\S)", t)
        hit = [b.split(":")[0] for b in blocks if b.startswith("utun") and re.search(r"inet 198\.1[89]\.", b)]
        if hit: return True, f"{hit[0]} has a 198.18.x address"
    elif ctx.platform.startswith("linux"):
        t = ctx.cmd(["ip", "-o", "-4", "addr"])
        m = re.search(r"^\d+:\s*(\S+)\s+inet 198\.1[89]\.", t, re.M)
        if m: return True, f"{m.group(1)} has a 198.18.x address"
    elif ctx.platform == "win32":
        t = ctx.cmd(["ipconfig"])
        if re.search(r"198\.1[89]\.\d+\.\d+", t) or re.search(r"(?i)adapter (Mihomo|Meta|FlClash|Clash|wintun)", t):
            return True, "a TUN adapter (Mihomo/Meta/FlClash/wintun or 198.18.x) is present"
    ip = ctx.resolve("claude.ai")
    if ip.startswith("198.18.") or ip.startswith("198.19."):
        return True, "system DNS returns fake-ip (198.18.x) — TUN DNS hijack active"
    if ctx.platform in ("darwin", "win32") or ctx.platform.startswith("linux"):
        return False, "no TUN interface / fake-ip seen"
    return None, "unknown on this OS"


def check_tun(ctx, exits_ok):
    up, how = tun_state(ctx)
    fix = ("Turn on TUN in the client (FlClash: 虚拟网卡/TUN; Clash Verge Rev: 虚拟网卡模式 + service mode) and keep System Proxy OFF — "
           "references/clients/<os>.md.")
    if up: return item("tun.up", "network", "TUN active", "pass", how)
    if up is None: return item("tun.up", "network", "TUN active", "skip", how, fix)
    if exits_ok:
        return item("tun.up", "network", "TUN active", "warn", how + "; exits are correct anyway (outside China, or another transparent proxy)", fix)
    return item("tun.up", "network", "TUN active", "fail", how, fix)


def check_dns_leak(ctx, show):
    found = {}
    tok = lambda: _sec.token_hex(6)  # noqa: E731
    for src, url, parse in (
            ("browserleaks", f"https://{tok()}.dns4.browserleaks.net/", lambda j: {ip: v[0] for ip, v in j.items() if isinstance(v, list) and v}),
            ("fastly", f"https://{tok()}.u.fastly-analytics.com/debug_resolver",
             lambda j: {j["dns_resolver_info"]["ip"]: j["dns_resolver_info"].get("cc", "")} if j.get("dns_resolver_info", {}).get("ip", "not found") != "not found" else {}),
            ("surfshark", f"https://{tok()}.ipv4.surfsharkdns.com/", lambda j: {ip: v.get("CountryCode", "") for ip, v in j.items() if isinstance(v, dict)})):
        st, _, body, _ = ctx.fetch(url, direct=True, timeout=12)
        if st != 200: continue
        try: found.update(parse(json.loads(body)))
        except (ValueError, KeyError, TypeError, AttributeError): continue
    if not found:
        return item("dns.leak", "network", "DNS resolvers seen by leak-test sites", "warn", "no leak-test site answered",
                    "Rerun later; or open https://ippure.com/dns-leak-detect in the browser.")
    cn = {ip: cc for ip, cc in found.items() if cc in ("CN",)}
    d = ", ".join(f"{mask(ip, show)}({cc or '?'})" for ip, cc in found.items())
    if cn:
        return item("dns.leak", "network", "DNS resolvers seen by leak-test sites", "fail", d,
                    "A mainland resolver is visible: keep TUN on with dns-hijack any:53, keep the profile's DNS (no fallback, "
                    "respect-rules: true), turn off 'Secure DNS' overrides pointing to CN DoH in the browser (chrome://settings/security).")
    return item("dns.leak", "network", "DNS resolvers seen by leak-test sites", "pass", d)


def check_os_dns(ctx, tun_up):
    servers = []
    if ctx.platform == "darwin":
        servers = re.findall(r"nameserver\[\d+\]\s*:\s*(\S+)", ctx.cmd(["scutil", "--dns"]))
    elif ctx.platform.startswith("linux"):
        servers = re.findall(r"(?m)^nameserver\s+(\S+)", read_text("/etc/resolv.conf") or "")
    cn = sorted(set(servers) & CN_RESOLVERS)
    if not servers: return item("dns.os", "network", "OS DNS servers", "skip", "not readable here")
    if cn and not tun_up:
        return item("dns.os", "network", "OS DNS servers", "warn", "mainland resolvers configured: " + ", ".join(cn),
                    "Without TUN DNS hijack, apps may query these directly. Turn TUN on (dns-hijack any:53).")
    return item("dns.os", "network", "OS DNS servers", "info", (("mainland resolvers configured (" + ", ".join(cn) + ") but hijacked by TUN")
                if cn else "no mainland public resolvers configured"))


# ---------------------------------------------------------------- config (proxy env, system proxy, relay, profile)
def rc_hits(ctx, rx):
    hits = []
    for rel in RC_FILES:
        p = ctx.home / rel
        t = read_text(p)
        if t is None: continue
        for i, line in enumerate(t.splitlines(), 1):
            if rx.search(line) and not line.lstrip().startswith("#"):
                hits.append((p, i))
    return hits


def claude_settings_env(ctx):
    env = {}
    for p in (ctx.home / ".claude" / "settings.json", ctx.home / ".claude" / "settings.local.json"):
        t = read_text(p)
        if not t: continue
        try: env.update({k: str(v) for k, v in (json.loads(t).get("env") or {}).items()})
        except (ValueError, AttributeError): pass
    return env


def check_proxy_env(ctx):
    live = [v for v in PROXY_VARS if ctx.env.get(v)]
    rc = rc_hits(ctx, RC_PROXY)
    cs = [k for k in claude_settings_env(ctx) if k in PROXY_VARS]
    if not (live or rc or cs):
        return item("env.proxy_vars", "config", "No *_PROXY environment variables", "pass", "none in this shell, shell profiles or Claude settings")
    where = ([f"this shell: {', '.join(live)}"] if live else []) + [f"{p}:{n}" for p, n in rc] + ([f"~/.claude/settings.json env: {', '.join(cs)}"] if cs else [])
    act = {"describe": "comment out these lines (backup kept): " + ", ".join(f"{p.name}:{n}" for p, n in rc), "kind": "comment",
           "targets": [(str(p), n) for p, n in rc]} if rc else None
    return item("env.proxy_vars", "config", "No *_PROXY environment variables", "fail", "; ".join(where),
                "IPPure-style detection flags proxy env for Claude Code. Delete the export lines, open a new terminal "
                "(`unset HTTPS_PROXY HTTP_PROXY ALL_PROXY https_proxy http_proxy all_proxy`), remove them from ~/.claude/settings.json "
                "'env', and rely on TUN (troubleshooting #15).", act)


def system_proxy(ctx):
    if ctx.platform == "darwin":
        out = ctx.cmd(["scutil", "--proxy"])
        if not out: return None, ""
        on = [k for k in ("HTTP", "HTTPS", "SOCKS") if re.search(rf"{k}Enable\s*:\s*1", out)]
        return bool(on), ("on: " + "/".join(on)) if on else "off"
    if ctx.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
                v = bool(winreg.QueryValueEx(k, "ProxyEnable")[0])
            return v, "ProxyEnable=" + str(int(v))
        except (OSError, ImportError):
            return None, ""
    return None, ""


def check_system_proxy(ctx):
    on, d = system_proxy(ctx)
    if on is None: return item("os.system_proxy", "config", "OS system proxy off", "skip", "not readable on this OS")
    if on:
        return item("os.system_proxy", "config", "OS system proxy off", "fail", d,
                    "Turn OFF 'System Proxy' / '系统代理' in FlClash or Clash Verge Rev (keep TUN on). The client re-enables it on start if "
                    "the toggle stays on, so change it in the client, not in OS settings.")
    return item("os.system_proxy", "config", "OS system proxy off", "pass", d)


def base_url_host(u):
    m = re.match(r"^\s*(\w+)://([^/\s:]+)(?::(\d+))?", u or "")
    return (m.group(1), m.group(2), m.group(3)) if m else (None, None, None)


def check_base_url(ctx):
    vals = []
    if ctx.env.get("ANTHROPIC_BASE_URL"): vals.append(("this shell", ctx.env["ANTHROPIC_BASE_URL"]))
    cs = claude_settings_env(ctx).get("ANTHROPIC_BASE_URL")
    if cs: vals.append(("~/.claude/settings.json env", cs))
    rc = rc_hits(ctx, RC_BASE)
    if not vals and not rc:
        return item("env.base_url", "config", "Claude Code talks to Anthropic directly (no relay base URL)", "pass", "ANTHROPIC_BASE_URL not set")
    hosts = []
    for where, u in vals:
        sch, host, port = base_url_host(u)
        hosts.append((where, sch, host, port))
    loopback = [h for h in hosts if h[2] in ("127.0.0.1", "localhost", "::1", "0.0.0.0")]
    remote = [h for h in hosts if h not in loopback]
    d = "; ".join(f"{w}: {s}://{h}{':' + p if p else ''}" for w, s, h, p in hosts) + ("; " if hosts and rc else "") + \
        ", ".join(f"{p.name}:{n}" for p, n in rc)
    if remote:
        return item("env.base_url", "config", "Claude Code talks to Anthropic directly (no relay base URL)", "fail", d + " (remote relay)",
                    "Relay base URLs are flagged by IPPure-style detection (hostname keyword lists). Unset ANTHROPIC_BASE_URL and let "
                    "Claude Code reach api.anthropic.com through TUN; keep a relay only if you accept that risk.")
    listening = [f"{h}:{p}" for _, _, h, p in loopback if p and netkit.port_listening(p, "127.0.0.1")]
    return item("env.base_url", "config", "Claude Code talks to Anthropic directly (no relay base URL)", "warn",
                d + " (local gateway" + (", listening" if listening else ", not listening") + ")",
                "A local gateway is an explicit opt-in (references/claude-code-gateway.md): Claude Code still sees a non-Anthropic base URL, "
                "which this kind of detection flags. Keep it only if you need it; otherwise unset ANTHROPIC_BASE_URL and use TUN.")


def find_profile(ctx, explicit=None):
    if explicit: return Path(explicit)
    gh = Path(ctx.env.get("GGPR_HOME") or ctx.home / ".config" / "goglobal-proxy")
    c = sorted(gh.glob("profile.*.yaml"), key=lambda p: p.stat().st_mtime)
    if c: return c[-1]
    for pat in ("Library/Application Support/com.follow.clash/profiles/*.yaml", ".local/share/com.follow.clash/profiles/*.yaml",
                "AppData/Roaming/com.follow/clash/profiles/*.yaml", "Library/Application Support/io.github.clash-verge-rev.clash-verge-rev/profiles/*.yaml",
                ".local/share/io.github.clash-verge-rev.clash-verge-rev/profiles/*.yaml", "AppData/Roaming/io.github.clash-verge-rev.clash-verge-rev/profiles/*.yaml"):
        c = sorted((Path(p) for p in glob.glob(str(ctx.home / pat))), key=lambda p: p.stat().st_mtime)
        if c: return c[-1]
    return None


def profile_rules(text):
    m = re.search(r"(?m)^rules:[ \t]*\n", text)
    if not m: return []
    out = []
    for l in text[m.end():].splitlines():
        if re.match(r"^[A-Za-z_]", l): break          # next top-level key
        s = l.strip()
        if s.startswith("- "): out.append(s[2:].split(" #")[0].strip().strip("'\""))
    return out


def residential_name(text, explicit=None):
    if explicit: return explicit
    m = re.search(r"(?m)^\s*-\s*DOMAIN-SUFFIX,claude\.ai,([^,\n]+)", text) or re.search(r"(?m)^\s*-\s*RULE-SET,claude,([^,\n]+)", text)
    return m.group(1).strip() if m else "🏠 美国住宅"


def check_profile_routes(ctx, path, res_group=None):
    if not path or not Path(path).is_file():
        return [item("profile.routes", "config", "Claude + IPPure hosts route via the residential group", "skip",
                     "no local profile found (cfg-hub users: pass --profile with a downloaded copy)")]
    import routing_sim
    text = read_text(path) or ""
    rules = profile_rules(text); res = residential_name(text, res_group)
    out, bad, opaque = [], [], []
    for h in CLAUDE_HOSTS + IPPURE_HOSTS:
        m = routing_sim.first_match(rules, h)
        tgt = (m.get("target") or "").strip()
        if tgt != res:
            (opaque if (m.get("opaque_before") and tgt in ("", "DIRECT")) and h in CLAUDE_HOSTS else bad).append(f"{h}→{tgt or '?'}")
    name = Path(path).name
    if bad:
        out.append(item("profile.routes", "config", "Claude + IPPure hosts route via the residential group", "fail",
                        f"{name}: " + ", ".join(bad), "Rebuild the profile with this skill version (modules/ai.yaml lists the IPPure check hosts) "
                        "and re-import it; for cfg-hub, save once after the Worker update."))
    else:
        out.append(item("profile.routes", "config", "Claude + IPPure hosts route via the residential group", "pass",
                        f"{name}: {len(CLAUDE_HOSTS + IPPURE_HOSTS)} hosts → {res}" + (f" (rule-set decided: {', '.join(opaque)})" if opaque else "")))
    m = re.search(r"(?m)^tun:\n((?:  [^\n]*\n)+)", text)
    if m and "enable: true" in m.group(1):
        out.append(item("profile.tun", "config", "Profile TUN block", "pass" if "any:53" in m.group(1) else "fail",
                        "enabled" + (" with dns-hijack" if "any:53" in m.group(1) else " WITHOUT dns-hijack"), "" if "any:53" in m.group(1)
                        else "Add dns-hijack: [any:53, tcp://any:53] (build_profile.py does this)."))
    else:
        out.append(item("profile.tun", "config", "Profile TUN block", "info", "disabled/absent — the client's own TUN toggle must be on (FlClash always uses its own)"))
    if re.search(r"(?m)^  fallback:", text):
        out.append(item("profile.dns", "config", "Profile DNS has no fallback", "fail", name, "Remove dns.fallback (leaks queries to the fallback resolvers)."))
    return out


# ---------------------------------------------------------------- environment / browser fingerprint
def os_timezone(ctx):
    if ctx.platform == "win32":
        w = ctx.cmd(["tzutil", "/g"]).strip()
        return WIN_TZ.get(w, w), "tzutil /g"
    try:
        tgt = os.readlink("/etc/localtime") if not ctx.env.get("_ACC_LOCALTIME") else ctx.env["_ACC_LOCALTIME"]
        m = re.search(r"zoneinfo/(.+)$", tgt)
        if m: return m.group(1), "/etc/localtime"
    except OSError:
        pass
    t = (read_text("/etc/timezone") or "").strip()
    return (t, "/etc/timezone") if t else ("", "")


def tz_fix_cmd(ctx):
    if ctx.platform == "darwin": return ["sudo", "systemsetup", "-settimezone", SUGGEST_TZ]
    if ctx.platform == "win32": return ["tzutil", "/s", "Singapore Standard Time"]
    return ["sudo", "timedatectl", "set-timezone", SUGGEST_TZ]


def check_timezone(ctx):
    tz, how = os_timezone(ctx)
    out = []
    manual = {"darwin": "System Settings → General → Date & Time: turn off 'Set time zone automatically', choose Singapore",
              "win32": "Settings → Time & language → Date & time: turn off 'Set time zone automatically', choose (UTC+08:00) Kuala Lumpur, Singapore"
              }.get(ctx.platform, "timedatectl set-timezone Asia/Singapore")
    if not tz:
        out.append(item("env.timezone", "environment", "OS timezone outside China", "skip", "not readable"))
    elif tz in CN_TZ:
        out.append(item("env.timezone", "environment", "OS timezone outside China", "fail", f"{tz} ({how})",
                        f"Claude Code and the browser read this zone. Switch to {SUGGEST_TZ} (same UTC+8, so clocks stay the same): {manual}; "
                        f"or `{' '.join(tz_fix_cmd(ctx))}`. Restart the browser and terminals afterwards.",
                        {"describe": f"set OS timezone to {SUGGEST_TZ}: {' '.join(tz_fix_cmd(ctx))}", "kind": "cmd", "cmd": tz_fix_cmd(ctx)}))
    elif tz in NEAR_TZ:
        out.append(item("env.timezone", "environment", "OS timezone outside China", "warn", f"{tz} ({how})",
                        f"Hong Kong / Macau / Taipei zones still look Chinese-speaking to this check; {SUGGEST_TZ} scores lower: {manual}.",
                        {"describe": f"set OS timezone to {SUGGEST_TZ}", "kind": "cmd", "cmd": tz_fix_cmd(ctx)}))
    else:
        out.append(item("env.timezone", "environment", "OS timezone outside China", "pass", f"{tz} ({how})"))
    tzenv = ctx.env.get("TZ", "").lstrip(":")
    rc = [(p, n) for p, n in rc_hits(ctx, RC_TZ)]
    if tzenv and (tzenv in CN_TZ or tzenv in NEAR_TZ) or rc:
        bad_rc = []
        for p, n in rc:
            line = (read_text(p) or "").splitlines()[n - 1]
            mm = RC_TZ.search(line)
            if mm and mm.group(1).lstrip(":") in CN_TZ | NEAR_TZ: bad_rc.append((p, n))
        if (tzenv in CN_TZ or tzenv in NEAR_TZ) or bad_rc:
            out.append(item("env.tz_var", "environment", "TZ environment variable not a China zone", "fail",
                            (f"TZ={tzenv} in this shell" if tzenv else "") + (" " if tzenv and bad_rc else "") + ", ".join(f"{p.name}:{n}" for p, n in bad_rc),
                            f"Remove the TZ export (or set TZ={SUGGEST_TZ}) and open a new terminal; Claude Code reads TZ before the OS zone.",
                            {"describe": "comment out the TZ lines (backup kept)", "kind": "comment", "targets": [(str(p), n) for p, n in bad_rc]} if bad_rc else None))
    if not any(i["id"] == "env.tz_var" for i in out):
        out.append(item("env.tz_var", "environment", "TZ environment variable not a China zone", "pass", f"TZ={tzenv or '(unset)'}"))
    return out


def os_languages(ctx):
    langs, locale = [], ""
    if ctx.platform == "darwin":
        langs = re.findall(r'"?([A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*)"?\s*,?\s*$', ctx.cmd(["defaults", "read", "-g", "AppleLanguages"]), re.M)
        locale = ctx.cmd(["defaults", "read", "-g", "AppleLocale"]).strip()
    elif ctx.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
                locale = winreg.QueryValueEx(k, "LocaleName")[0]
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International\User Profile") as k:
                langs = list(winreg.QueryValueEx(k, "Languages")[0])
        except (OSError, ImportError):
            pass
    return [l for l in langs if l != "AppleLanguages"], locale


def is_zh_cn(tag):
    t = (tag or "").replace("_", "-").lower()
    return t in ("zh", "zh-cn", "zh-hans", "zh-hans-cn", "zh-sg") or t.startswith("zh-hans") or t.startswith("zh-cn")


def check_locale(ctx):
    envs = {k: ctx.env[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE") if ctx.env.get(k)}
    langs, locale = os_languages(ctx)
    flagged = [f"{k}={v}" for k, v in envs.items() if re.search(r"zh_CN|zh-CN|zh_Hans", v)]
    if langs and is_zh_cn(langs[0]): flagged.append(f"OS languages first={langs[0]}")
    if locale and re.search(r"_CN$|-CN$", locale): flagged.append(f"OS region locale={locale}")
    d = ", ".join(f"{k}={v}" for k, v in envs.items()) or "no LANG/LC_* set"
    d += f"; OS languages={','.join(langs[:3]) or '?'} locale={locale or '?'}"
    if flagged:
        return item("env.locale", "environment", "OS / terminal locale not zh-CN first", "warn", "; ".join(flagged),
                    "Partly fixable: keep Chinese if you need it, but put English first and set Region to Singapore/US "
                    "(macOS: System Settings → General → Language & Region; Windows: Settings → Time & language → Language & region). "
                    "Terminal: export LANG=en_US.UTF-8 in your shell profile.")
    return item("env.locale", "environment", "OS / terminal locale not zh-CN first", "pass", d)


def chromium_dirs(ctx):
    h = ctx.home
    if ctx.platform == "darwin":
        base = {"Chrome": h / "Library/Application Support/Google/Chrome", "Edge": h / "Library/Application Support/Microsoft Edge",
                "Brave": h / "Library/Application Support/BraveSoftware/Brave-Browser"}
    elif ctx.platform == "win32":
        la = Path(ctx.env.get("LOCALAPPDATA") or h / "AppData/Local")
        base = {"Chrome": la / "Google/Chrome/User Data", "Edge": la / "Microsoft/Edge/User Data", "Brave": la / "BraveSoftware/Brave-Browser/User Data"}
    else:
        base = {"Chrome": h / ".config/google-chrome", "Chromium": h / ".config/chromium", "Edge": h / ".config/microsoft-edge",
                "Brave": h / ".config/BraveSoftware/Brave-Browser"}
    return {k: v for k, v in base.items() if v.is_dir()}


def chromium_profiles(d):
    return [p for p in sorted(d.iterdir()) if p.is_dir() and (p.name == "Default" or p.name.startswith("Profile ")) and (p / "Preferences").is_file()]


def firefox_profiles(ctx):
    h = ctx.home
    roots = {"darwin": [h / "Library/Application Support/Firefox/Profiles"], "win32": [Path(ctx.env.get("APPDATA") or h / "AppData/Roaming") / "Mozilla/Firefox/Profiles"]
             }.get(ctx.platform, [h / ".mozilla/firefox", h / "snap/firefox/common/.mozilla/firefox"])
    return [p for r in roots if r.is_dir() for p in sorted(r.iterdir()) if (p / "prefs.js").is_file()]


def ff_pref(text, key):
    m = re.search(r'user_pref\("' + re.escape(key) + r'",\s*("?)(.*?)\1\);', text or "")
    return m.group(2) if m else None


def check_browser_lang(ctx):
    rows, flagged = [], []
    for name, d in chromium_dirs(ctx).items():
        for p in chromium_profiles(d):
            try: prefs = json.loads(read_text(p / "Preferences") or "{}")
            except ValueError: continue
            al = ((prefs.get("intl") or {}).get("accept_languages") or "")
            first = al.split(",")[0] if al else "(follows OS/app language)"
            rows.append(f"{name}/{p.name}: {al or first}")
            if al and is_zh_cn(first): flagged.append(f"{name}/{p.name}")
    for p in firefox_profiles(ctx):
        t = read_text(p / "prefs.js")
        al = ff_pref(t, "intl.accept_languages")
        rows.append(f"Firefox/{p.name}: {al or '(build default)'}")
        if al and is_zh_cn(al.split(",")[0]): flagged.append(f"Firefox/{p.name}")
    langs, _ = os_languages(ctx)
    if ctx.platform == "darwin":
        rows.append(f"Safari (AppleLanguages): {','.join(langs[:3]) or '?'}")
        if langs and is_zh_cn(langs[0]): flagged.append("Safari")
    if not rows: return item("browser.lang", "browser", "Browser language list not zh-CN first", "skip", "no browser profiles found")
    if flagged:
        return item("browser.lang", "browser", "Browser language list not zh-CN first", "warn", "; ".join(rows),
                    "Move English (United States) to the top: Chrome/Edge chrome://settings/languages (edge://settings/languages); "
                    "Firefox about:preferences → Language → Choose…; Safari follows the macOS language order. Chinese can stay lower in the list. "
                    "Close the browser before editing preferences files by hand (not recommended).")
    return item("browser.lang", "browser", "Browser language list not zh-CN first", "pass", "; ".join(rows))


def font_files(ctx):
    h = ctx.home
    dirs = {"darwin": ["/System/Library/Fonts", "/Library/Fonts", str(h / "Library/Fonts"), "/System/Library/AssetsV2"],
            "win32": [str(Path(ctx.env.get("WINDIR", "C:/Windows")) / "Fonts"), str(Path(ctx.env.get("LOCALAPPDATA") or h / "AppData/Local") / "Microsoft/Windows/Fonts")]
            }.get(ctx.platform, ["/usr/share/fonts", "/usr/local/share/fonts", str(h / ".local/share/fonts"), str(h / ".fonts")])
    if ctx.env.get("_ACC_FONT_DIRS") is not None: dirs = [d for d in ctx.env["_ACC_FONT_DIRS"].split(os.pathsep) if d]   # tests
    names = []
    for d in dirs:
        for root, _, files in os.walk(d):
            names += [f for f in files if f.lower().endswith((".ttf", ".ttc", ".otf", ".otc"))]
            if len(names) > 20000: break
    if ctx.platform.startswith("linux"):
        names += ctx.cmd(["fc-list", ":", "family"]).splitlines()
    return names


def check_fonts(ctx):
    names = [n.lower() for n in font_files(ctx)]
    addon = sorted({k for k, rx in FONT_ADDON.items() if any(re.search(rx, n) for n in names)})
    system = sorted({k for k, rx in FONT_SYSTEM_MAC.items() if any(re.search(rx, n) for n in names)}) if ctx.platform == "darwin" else []
    d = (f"add-on: {', '.join(addon)}" if addon else "no add-on Chinese fonts") + (f"; macOS built-in: {', '.join(system)}" if system else "")
    return item("browser.fonts", "browser", "Chinese-only fonts (informational)", "info", d,
                ("Partly fixable. Add-on fonts (installed by WPS, Office, input methods, design tools) can be disabled in Font Book / "
                 "Settings → Fonts if you do not need them; built-in macOS/Windows CJK fonts are normal worldwide and should stay. "
                 "IPPure counts them anyway, so a residual font score is expected.") if addon or system else "")


def mac_policy(ctx, domain, key):
    v = ctx.cmd(["defaults", "read", domain, key]).strip()
    if v: return v
    return ctx.cmd(["defaults", "read", f"/Library/Managed Preferences/{domain}", key]).strip()


def win_policy(ctx, path, key):
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, path) as k: return str(winreg.QueryValueEx(k, key)[0])
            except OSError: continue
    except ImportError:
        pass
    return ""


def linux_policy(dirs, key):
    for d in dirs:
        for f in glob.glob(d + "/*.json"):
            try:
                v = json.loads(read_text(f) or "{}").get(key)
                if v: return str(v)
            except ValueError: pass
    return ""


def check_webrtc(ctx):
    rows, weak, actions = [], [], []
    cdirs = chromium_dirs(ctx)
    pol = {"Chrome": ("com.google.Chrome", r"SOFTWARE\Policies\Google\Chrome", ["/etc/opt/chrome/policies/managed", "/etc/chromium/policies/managed"]),
           "Edge": ("com.microsoft.Edge", r"SOFTWARE\Policies\Microsoft\Edge", ["/etc/opt/edge/policies/managed"]),
           "Brave": ("com.brave.Browser", r"SOFTWARE\Policies\BraveSoftware\Brave", ["/etc/brave/policies/managed"]),
           "Chromium": ("org.chromium.Chromium", r"SOFTWARE\Policies\Chromium", ["/etc/chromium/policies/managed"])}
    for name, d in cdirs.items():
        dom, reg, ldirs = pol[name]
        v = mac_policy(ctx, dom, "WebRtcIPHandlingPolicy") if ctx.platform == "darwin" else \
            win_policy(ctx, reg, "WebRtcIPHandlingPolicy") if ctx.platform == "win32" else linux_policy(ldirs, "WebRtcIPHandlingPolicy")
        if not v:
            for p in chromium_profiles(d):
                try: v = (json.loads(read_text(p / "Preferences") or "{}").get("webrtc") or {}).get("ip_handling_policy") or ""
                except ValueError: v = ""
                if v: break
        rows.append(f"{name}: {v or 'default'}")
        if v not in WEBRTC_GOOD:
            weak.append(name)
            if ctx.platform == "darwin":
                actions.append(["defaults", "write", dom, "WebRtcIPHandlingPolicy", "-string", "default_public_interface_only"])
            elif ctx.platform == "win32":
                actions.append(["reg", "add", "HKCU\\" + reg, "/v", "WebRtcIPHandlingPolicy", "/t", "REG_SZ", "/d", "default_public_interface_only", "/f"])
    for p in firefox_profiles(ctx):
        t = read_text(p / "prefs.js")
        ok = ff_pref(t, "media.peerconnection.ice.default_address_only") == "true" or ff_pref(t, "media.peerconnection.enabled") == "false"
        rows.append(f"Firefox/{p.name}: {'limited' if ok else 'default'}")
        if not ok: weak.append(f"Firefox/{p.name}")
    if not rows: return item("browser.webrtc", "browser", "WebRTC limited to the public (tunnelled) interface", "skip", "no browsers found")
    if weak:
        return item("browser.webrtc", "browser", "WebRTC limited to the public (tunnelled) interface", "warn", "; ".join(rows),
                    "Chromium browsers: set policy WebRtcIPHandlingPolicy=default_public_interface_only (fix below, restart the browser; chrome://policy "
                    "shows it) or install Google's 'WebRTC Network Limiter' extension. Do NOT use disable_non_proxied_udp with TUN (no proxy is "
                    "configured, so calls break). Firefox: about:config → media.peerconnection.ice.default_address_only = true. "
                    "With TUN on and this profile, STUN to the servers IPPure probes leaves via the residential group.",
                    {"describe": "set WebRtcIPHandlingPolicy=default_public_interface_only for: " + ", ".join(w for w in weak if not w.startswith("Firefox")),
                     "kind": "cmds", "cmds": actions} if actions else None)
    return item("browser.webrtc", "browser", "WebRTC limited to the public (tunnelled) interface", "pass", "; ".join(rows))


# ---------------------------------------------------------------- CheckCC v1.1.1 scoring (scripted estimate)
def tz_offset_hours(tz):
    try:
        from zoneinfo import ZoneInfo
        off = dt.datetime.now(ZoneInfo(tz)).utcoffset()
        h = off.total_seconds() / 3600
        return int(h) if h == int(h) else h
    except Exception:
        return None


def synth_ua(platform):
    """The OS part of the user agent is what CheckCC reads for emoji style; the browser part is unknown outside the browser."""
    return {"darwin": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", "win32": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }.get(platform, "Mozilla/5.0 (X11; Linux x86_64)")


def browser_languages(ctx):
    """First Chromium/Firefox accept_languages list found, else the OS language list (Safari / 'follow OS' browsers)."""
    for _, d in chromium_dirs(ctx).items():
        for p in chromium_profiles(d):
            try: al = ((json.loads(read_text(p / "Preferences") or "{}").get("intl") or {}).get("accept_languages") or "")
            except ValueError: al = ""
            if al: return [x.strip() for x in al.split(",") if x.strip()], f"Chromium {p.name}"
    for p in firefox_profiles(ctx):
        al = ff_pref(read_text(p / "prefs.js"), "intl.accept_languages")
        if al: return [x.strip() for x in al.split(",") if x.strip()], f"Firefox {p.name}"
    langs, _ = os_languages(ctx)
    if langs: return langs, "OS language list"
    lang = (ctx.env.get("LANG") or "").split(".")[0].replace("_", "-")
    return ([lang] if lang and lang not in ("C", "POSIX") else []), "LANG"


def checkcc_snapshot(ctx, exit_country=None):
    import envcheck_engine as ee
    tz, _ = os_timezone(ctx)
    tz = ctx.env.get("TZ", "").lstrip(":") or tz
    langs, src = browser_languages(ctx)
    _, oslocale = os_languages(ctx)
    loc = (oslocale or (ctx.env.get("LC_ALL") or ctx.env.get("LANG") or "").split(".")[0]).split("@")[0].replace("_", "-") or None
    if loc in ("C", "POSIX"): loc = None
    if langs and (not loc or loc.split("-")[0] != langs[0].split("-")[0]): loc = langs[0]   # Intl locale follows the UI language
    return {"languages": langs, "timezone": tz or None, "locale": loc, "userAgent": synth_ua(ctx.platform), "platform": None, "brands": "",
            "offsetHours": tz_offset_hours(tz) if tz else 0, "fonts": ee.fonts_from_files(font_files(ctx)), "country": exit_country,
            "_language_source": src}


def exit_country_of(items):
    for i in items:
        if i["id"] == "exit.claude.ai":
            m = re.search(r"loc=([A-Z]{2})", i["detail"]); return m.group(1) if m else None
    return None


def check_checkcc(ctx, exit_country=None):
    """Same weights/thresholds as CheckCC; browser-only signals (canvas fonts, real UA, WebView) come from `acceptance.py envcheck`."""
    import envcheck_engine as ee
    snap = checkcc_snapshot(ctx, exit_country)
    r = ee.evaluate(snap)
    hits = [x for x in r["signals"] if x["contribution"] > 0]
    detail = (f"CheckCC-equivalent score {r['rawScore']}/100 ({r['level']}); region profile {r['matchedRegion'] or 'none'} "
              f"({r['regionScore']}); languages from {snap['_language_source']}; " +
              ("; ".join(f"{x['id']}={x['value']} (+{x['contribution']})" for x in hits) or "no weighted signal hit"))
    fix = " ".join(f"[{x['id']}] {ee.REMEDIATION[x['id']]}" for x in hits if x["id"] in ee.REMEDIATION)
    st = {"supported": "pass", "light": "warn", "high": "warn", "restricted": "fail"}[r["level"]]
    out = [item("env.checkcc_score", "environment", "CheckCC-equivalent environment score (scripted estimate)", st, detail, fix)]
    # consistency: exit country vs OS timezone vs locale vs browser languages
    conflicts = []
    tz = snap["timezone"] or ""
    if exit_country and exit_country != "CN":
        if tz in CN_TZ: conflicts.append(f"exit {exit_country} vs timezone {tz}")
        if snap["languages"] and is_zh_cn(snap["languages"][0]): conflicts.append(f"exit {exit_country} vs first language {snap['languages'][0]}")
        if snap["locale"] and is_zh_cn(snap["locale"]): conflicts.append(f"exit {exit_country} vs locale {snap['locale']}")
    if not exit_country:
        out.append(item("env.consistency", "environment", "Exit country, timezone, locale and languages agree", "skip", "exit country unknown"))
    elif conflicts:
        out.append(item("env.consistency", "environment", "Exit country, timezone, locale and languages agree", "warn", "; ".join(conflicts),
                        ee.REMEDIATION["regionConsistency"]))
    else:
        out.append(item("env.consistency", "environment", "Exit country, timezone, locale and languages agree", "pass",
                        f"exit {exit_country}, timezone {tz or '?'}, locale {snap['locale'] or '?'}, first language {(snap['languages'] or ['?'])[0]}"))
    return out, r


def envcheck_items(payload):
    """Turn the local page's posted result into report items (one per hit signal, each with its remediation)."""
    import envcheck_engine as ee
    res = payload.get("result") or {}
    sigs = res.get("signals") or []
    lvl = res.get("level") or ee.level(int(res.get("rawScore") or 0))
    st = {"supported": "pass", "light": "warn", "high": "warn", "restricted": "fail"}.get(lvl, "warn")
    out = [item("browser.envcheck", "browser", "Local envcheck page (CheckCC v1.1.1 rules, in the real browser)", st,
                f"score {res.get('rawScore')}/100 ({lvl}); region profile {res.get('matchedRegion') or 'none'} ({res.get('regionScore')})")]
    for x in sigs:
        hit = (x.get("contribution") or 0) > 0 or (x.get("ext") and (x.get("score") or 0) > 0)
        if not hit: continue
        out.append(item(f"browser.envcheck.{x.get('id')}", "browser", f"envcheck: {x.get('id')}" + (" (extension)" if x.get("ext") else ""),
                        "warn" if x.get("ext") or x.get("id") != "country" else "fail",
                        f"{x.get('value')}" + ("" if x.get("ext") else f" (+{x.get('contribution')})"), ee.REMEDIATION.get(x.get("id"), "")))
    al = payload.get("accept_language")
    if al:
        first = al.split(",")[0].split(";")[0].strip()
        out.append(item("browser.accept_language", "browser", "Accept-Language header (what every site sees)", "warn" if is_zh_cn(first) else "pass",
                        al[:120], ee.REMEDIATION["language"] if is_zh_cn(first) else ""))
    return out


ENVCHECK_DIR = HERE.parent / "assets" / "envcheck"
ENVCHECK_FILES = {"/": "index.html", "/index.html": "index.html", "/engine.js": "engine.js", "/page.js": "page.js"}


def serve_envcheck(timeout=300, open_browser=True, port=0, out=print, on_ready=None):
    """Serve assets/envcheck on 127.0.0.1 with a one-time token; return the posted payload (or None on timeout)."""
    import http.server, threading, webbrowser, urllib.parse
    token = _sec.token_urlsafe(16)
    box = {"payload": None, "accept_language": None}
    done = threading.Event()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
            self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self' https://ipinfo.io https://v6.ipinfo.io https://claude.ai; "
                             "img-src 'self' data:; style-src 'self' 'unsafe-inline'")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            f = ENVCHECK_FILES.get(u.path)
            if not f: return self._send(404, b"not found")
            if f == "index.html": box["accept_language"] = self.headers.get("Accept-Language")
            ctype = "text/html; charset=utf-8" if f.endswith(".html") else "application/javascript; charset=utf-8"
            self._send(200, (ENVCHECK_DIR / f).read_bytes(), ctype)

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            if u.path != "/report" or q.get("token", [""])[0] != token: return self._send(403, b"bad token")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 512 * 1024: return self._send(413, b"too large")
            try: data = json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError: return self._send(400, b"bad json")
            if not isinstance(data, dict): return self._send(400, b"bad json")
            data["accept_language"] = box["accept_language"]
            box["payload"] = data; self._send(200, b"ok"); done.set()

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    url = "http://127.0.0.1:%d/" % srv.server_address[1] + "?token=" + token   # one-time local token
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    out(f"envcheck page: {url}\n(open it in the browser you use for Claude; it posts results back here; waiting up to {timeout}s)")
    if on_ready: on_ready(url)
    if open_browser:
        try: webbrowser.open(url)
        except Exception: pass
    done.wait(timeout)
    srv.shutdown(); srv.server_close()
    return box["payload"]


# ---------------------------------------------------------------- run / fix / report
QUICK = {"exit", "tun", "dns.leak", "env.proxy_vars", "os.system_proxy", "env.base_url"}


def run_checks(ctx, expected=None, profile=None, quick=False, show=False, res_group=None):
    items = check_exits(ctx, expected, show)
    exits_ok = all(i["status"] == "pass" for i in items if i["id"].startswith("exit."))
    tun = check_tun(ctx, exits_ok and bool(expected)); items.append(tun)
    items.append(check_dns_leak(ctx, show))
    if not quick: items.append(check_os_dns(ctx, tun["status"] == "pass"))
    items += [check_proxy_env(ctx), check_system_proxy(ctx), check_base_url(ctx)]
    if not quick:
        items += check_profile_routes(ctx, find_profile(ctx, profile), res_group)
        items += check_timezone(ctx)
        items += [check_locale(ctx), check_browser_lang(ctx), check_fonts(ctx), check_webrtc(ctx)]
        try:
            items += check_checkcc(ctx, exit_country_of(items))[0]
        except Exception as e:                       # never let the estimate break the network/config verdict
            items.append(item("env.checkcc_score", "environment", "CheckCC-equivalent environment score (scripted estimate)", "skip", str(e)[:120]))
    return items


def verdict(items):
    core = [i for i in items if i["category"] in ("network", "config")]
    bad = [i for i in core if i["status"] in ("fail", "warn")]
    fails = [i for i in core if i["status"] == "fail"]
    env = [i for i in items if i["category"] in ("environment", "browser") and i["status"] in ("fail", "warn")]
    return {"pass_bar": not bad, "network_config_fail": len(fails), "network_config_warn": len(bad) - len(fails),
            "fingerprint_signals": [i["id"] for i in env]}


RESIDUAL = ("IPPure's score is an estimate of how 'Chinese' this environment looks to Claude's telemetry; even with every item green, "
            "built-in fonts and account history remain. These settings lower network-environment risk only — nothing here guarantees an account "
            "will not be restricted; follow Anthropic's supported-regions policy.")


def comment_out(path, linenos):
    p = Path(path); txt = p.read_text(encoding="utf-8")
    bak = p.with_name(p.name + ".bak-acceptance-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    bak.write_text(txt, encoding="utf-8")
    lines = txt.splitlines(keepends=True)
    for n in linenos:
        if not lines[n - 1].lstrip().startswith("#"): lines[n - 1] = "# disabled by goglobal acceptance: " + lines[n - 1]
    p.write_text("".join(lines), encoding="utf-8")
    return bak


def apply_fixes(ctx, items, out=print):
    done = []
    for i in items:
        a = i.get("action")
        if not a or i["status"] not in ("fail", "warn"): continue
        out(f"\n[{i['id']}] {i['title']}\n  change: {a['describe']}")
        if ctx.inp("  Apply this change? [y/N] ").strip().lower() not in ("y", "yes"):
            out("  skipped"); continue
        if a["kind"] == "comment":
            by = {}
            for p, n in a["targets"]: by.setdefault(p, []).append(n)
            for p, ns in by.items(): out(f"  backup: {comment_out(p, ns)}")
        elif a["kind"] == "cmd":
            subprocess.run(a["cmd"])
        elif a["kind"] == "cmds":
            for c in a["cmds"]: subprocess.run(c)
        done.append(i["id"])
    return done


ICON = {"pass": "✅", "warn": "⚠️", "fail": "❌", "info": "ℹ️", "skip": "⏭️"}


def to_markdown(rep):
    v = rep["verdict"]
    L = [f"# Acceptance report — {rep['at']}", "", f"Standard: {rep['standard']}  ", f"Mode: {rep['mode']}  ",
         f"**Pass bar (network + config all green): {'PASS' if v['pass_bar'] else 'NOT YET'}** "
         f"({v['network_config_fail']} fail, {v['network_config_warn']} warn); fingerprint signals: {', '.join(v['fingerprint_signals']) or 'none'}", ""]
    for cat in ("network", "config", "environment", "browser"):
        rows = [i for i in rep["items"] if i["category"] == cat]
        if not rows: continue
        L += [f"## {cat}", "", "| | item | detail | remediation |", "|---|---|---|---|"]
        for i in rows:
            L.append(f"| {ICON[i['status']]} {i['status']} | {i['title']} | {i['detail'].replace('|', '/')} | {i['fix'].replace('|', '/')} |")
        L.append("")
    if rep.get("envcheck"):
        e = rep["envcheck"]
        L += ["## Local envcheck page (CheckCC v1.1.1 rules, MIT © yacuo/CheckCC)", "", f"score: {e.get('rawScore')} ({e.get('level')}), "
              f"region profile {e.get('matchedRegion') or 'none'} ({e.get('regionScore')})  ", f"recorded: {e.get('recorded_at', '')}", ""]
    for key, title in (("ippure", "ippure.com/claude.html (read in the browser)"), ("checkcc", "checkcc.org (read in the browser)")):
        if rep.get(key):
            L += [f"## {title}", "", f"score: {rep[key].get('score')}  ", f"items: {rep[key].get('items')}  ", f"note: {rep[key].get('note', '')}", ""]
    L += ["## Residual", "", RESIDUAL, ""]
    return "\n".join(L)


def save_report(rep, out_dir=None):
    import private
    d = Path(out_dir) if out_dir else private.config_dir() / "reports"
    private.ensure_dir(d)
    stem = "acceptance-" + rep["at"].replace(":", "").replace("-", "")[:15]
    j = private.private_write(d / (stem + ".json"), json.dumps(rep, ensure_ascii=False, indent=2), backup=False)
    m = private.private_write(d / (stem + ".md"), to_markdown(rep), backup=False)
    return j, m


def print_items(items, out=print):
    for cat in ("network", "config", "environment", "browser"):
        rows = [i for i in items if i["category"] == cat]
        if not rows: continue
        out(f"\n== {cat}")
        for i in rows:
            out(f"  [{i['status'].upper():4}] {i['title']}: {i['detail']}")
            if i["fix"] and i["status"] in ("fail", "warn", "info"): out(f"         → {i['fix']}")


BROWSER_GUIDE = """Browser stage — three pages, in this order
Before: TUN on, System Proxy off, the profile from this skill imported (ippure.com, checkcc.org and their check hosts route via 🏠 美国住宅).
A. Local envcheck page (bundled; CheckCC v1.1.1 rules, MIT © yacuo/CheckCC):  acceptance.py envcheck
   It serves http://127.0.0.1:<port>/?token=<long-random-token> ; open that URL in the browser you use for Claude (computer-use agent: open it yourself;
   chat/shell-only agent: give the human the URL). The page posts its signals back; the report gets one item per hit signal + remediation.
B. https://ippure.com/claude.html — the user's final acceptance standard (steps 1–4 below), then: acceptance.py record --page ippure …
C. https://checkcc.org — external cross-check of the same CheckCC rules plus its server-side view: read the score, risk label and each
   red card; then: acceptance.py record --page checkcc --score <N> --item timezone=... --note "..."
   (Do not click the sponsor / promo links on that site.)
IPPure, computer-use agent:
  1. Open a normal (not incognito) window of the browser you use for Claude; go to https://ippure.com/claude.html
  2. Wait until every card finishes loading (about 10–20 s; the DNS and WebRTC cards load last).
  3. Read: the overall score / risk level, claude.com + claude.ai exit IP and country, WebRTC result (any CN operator IP?),
     DNS servers (any in CN?), system timezone, browser language, Chinese fonts, emoji style.
  4. Do not log in, click ads or change settings on the page. Take a screenshot for the report.
Chat / shell-only agent: ask the human to open the page and read out exactly the items in step 3 (or paste a screenshot).
Then store it:  acceptance.py record --score <N> --item exit=pass --item webrtc=pass --item dns=pass --item timezone=... --note "..."
Pass bar: exits = your residential IP, no CN WebRTC/DNS, timezone not Asia/Shanghai|Urumqi; then the score as low as achievable.
Residual (fonts, emoji style) is expected and documented — never promise an account will not be banned."""


def latest_report(out_dir=None):
    import private
    d = Path(out_dir) if out_dir else private.config_dir() / "reports"
    c = sorted(d.glob("acceptance-*.json"))
    return c[-1] if c else None


def merge_envcheck(payload, report=None, out_dir=None, as_json=False, out=print):
    import private
    items = envcheck_items(payload)
    rp = Path(report) if report else latest_report(out_dir)
    if rp and rp.is_file():
        rep = json.loads(rp.read_text(encoding="utf-8"))
    else:
        rep = {"at": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "standard": "https://ippure.com/claude.html",
               "mode": "envcheck only", "platform": sys.platform, "items": [], "fixed": [], "residual": RESIDUAL}
    rep["items"] = [i for i in rep["items"] if not (i["id"].startswith("browser.envcheck") or i["id"] == "browser.accept_language")]
    rep["items"] += [{k: v for k, v in i.items() if k != "action"} | {"fixable": False} for i in items]
    res = payload.get("result") or {}
    rep["envcheck"] = {k: res.get(k) for k in ("rawScore", "level", "matchedRegion", "regionScore")} | {
        "signals": res.get("signals"), "exits": payload.get("exits"), "recorded_at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    rep["verdict"] = verdict([Item(i) for i in rep["items"]])
    if rp and rp.is_file():
        private.private_write(rp, json.dumps(rep, ensure_ascii=False, indent=2), backup=False)
        private.private_write(rp.with_suffix(".md"), to_markdown(rep), backup=False); where = rp
    else:
        where, _ = save_report(rep, out_dir)
    if as_json: out(json.dumps(rep["envcheck"], ensure_ascii=False, indent=2))
    else:
        print_items(items, out)
        out(f"\nenvcheck score {res.get('rawScore')} ({res.get('level')}) merged into {where}")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv.pop(0) if argv and argv[0] in ("run", "browser-guide", "record", "envcheck") else "run"
    if cmd == "browser-guide":
        print(BROWSER_GUIDE); return 0
    if cmd == "envcheck":
        ap = argparse.ArgumentParser(prog="acceptance.py envcheck")
        ap.add_argument("--timeout", type=int, default=300); ap.add_argument("--no-open", action="store_true"); ap.add_argument("--port", type=int, default=0)
        ap.add_argument("--report"); ap.add_argument("--out-dir"); ap.add_argument("--json", action="store_true")
        a = ap.parse_args(argv)
        payload = serve_envcheck(a.timeout, not a.no_open, a.port)
        if not payload: print("no result received (timeout) — open the URL in the browser and rerun", file=sys.stderr); return 1
        return merge_envcheck(payload, a.report, a.out_dir, a.json)
    if cmd == "record":
        ap = argparse.ArgumentParser(prog="acceptance.py record")
        ap.add_argument("--page", choices=["ippure", "checkcc"], default="ippure"); ap.add_argument("--score", required=True); ap.add_argument("--item", action="append", default=[]); ap.add_argument("--note", default="")
        ap.add_argument("--report"); ap.add_argument("--out-dir")
        a = ap.parse_args(argv)
        rp = Path(a.report) if a.report else latest_report(a.out_dir)
        if not rp or not rp.is_file(): print("no acceptance report yet — run acceptance.py first", file=sys.stderr); return 2
        rep = json.loads(rp.read_text(encoding="utf-8"))
        rep[a.page] = {"score": a.score, "items": dict(x.split("=", 1) for x in a.item if "=" in x), "note": a.note,
                         "recorded_at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
        import private
        private.private_write(rp, json.dumps(rep, ensure_ascii=False, indent=2), backup=False)
        private.private_write(rp.with_suffix(".md"), to_markdown(rep), backup=False)
        print(f"recorded into {rp}"); return 0
    ap = argparse.ArgumentParser(prog="acceptance.py", description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--report-only", action="store_true", help="default: change nothing, ask nothing")
    g.add_argument("--fix", action="store_true", help="offer safe local fixes, each only after you type y")
    ap.add_argument("--quick", action="store_true", help="network + proxy/relay items only (daily health check)")
    ap.add_argument("--expected-ip"); ap.add_argument("--values"); ap.add_argument("--profile"); ap.add_argument("--res-group")
    ap.add_argument("--out-dir"); ap.add_argument("--no-save", action="store_true"); ap.add_argument("--show-ips", action="store_true")
    ap.add_argument("--json", action="store_true", help="print the JSON report to stdout")
    a = ap.parse_args(argv)
    ctx = Ctx()
    expected = a.expected_ip or ctx.env.get("RESIDENTIAL_EXIT_IP")
    if not expected:
        try:
            import private
            vp = Path(a.values) if a.values else private.config_dir() / "values.env"
            if vp.is_file(): expected = private.read_env(vp).get("RESIDENTIAL_EXIT_IP") or None
        except (OSError, ValueError, ImportError):
            pass
    items = run_checks(ctx, expected, a.profile, a.quick, a.show_ips, a.res_group)
    mode = "fix" if a.fix else "report-only"
    fixed = apply_fixes(ctx, items) if a.fix else []
    rep = {"at": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "standard": "https://ippure.com/claude.html",
           "mode": mode + (" (quick)" if a.quick else ""), "platform": ctx.platform, "expected_ip_given": bool(expected),
           "items": [{k: v for k, v in i.items() if k != "action"} | {"fixable": bool(i.get("action"))} for i in items],
           "fixed": fixed, "verdict": verdict(items), "residual": RESIDUAL}
    if a.json: print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print_items(items)
        v = rep["verdict"]
        print(f"\nPass bar (network + config green): {'PASS' if v['pass_bar'] else 'NOT YET'} — {v['network_config_fail']} fail, "
              f"{v['network_config_warn']} warn; fingerprint signals: {', '.join(v['fingerprint_signals']) or 'none'}")
        if mode == "report-only" and any(i.get("action") and i["status"] in ("fail", "warn") for i in items):
            print("Some items have a local fix: rerun with --fix to review each change (nothing is applied without your y).")
        print("Next: the browser stage — acceptance.py browser-guide\n" + RESIDUAL)
    if not a.no_save:
        j, m = save_report(rep, a.out_dir)
        if not a.json: print(f"report: {m}")
    return 1 if rep["verdict"]["network_config_fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
