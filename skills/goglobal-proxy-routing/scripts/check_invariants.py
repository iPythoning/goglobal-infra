#!/usr/bin/env python3
"""Static safety checks for a rendered mihomo profile (no network).

Checks
 1. Every option reachable from STRICT groups (Claude, LinkedIn target, payments) exits at the single
    residential IP: a socks5/http proxy whose server == RESIDENTIAL_SOCKS5_HOST, or a node listed in
    RESIDENTIAL_RELAY_NODES (server-side chain the client cannot see). Provider members (use:),
    DIRECT, other proxies => FAIL.
 2. Rules for claude/anthropic, linkedin and payment rule-sets point at STRICT groups; LinkedIn and
    Claude rules come before any broad CN/MATCH rule.
 3. DNS: nameserver entries are DoH routed via a STRICT/US group (#group), nameserver-policy only for
    geosite:cn/private, no `fallback`, respect-rules true, ipv6 false.
 4. OpenAI airport backup excludes 香港; TikTok group cannot reach a HK group or HK filter.
 5. QUIC (UDP 443) reject rules exist for OpenAI and Claude domains.
Usage: check_invariants.py PROFILE VALUES_ENV
"""
import sys, re
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
sys.path.insert(0, __import__("os").path.dirname(__file__))
from render_profile import load_env

STRICT_GROUPS = ["🇺🇸 Claude", "🇺🇸 US-住宅·直连", "💳 支付·银行"]
fails, warns = [], []

def main(profile, envp):
    env = load_env(envp)
    res_host = env.get("RESIDENTIAL_SOCKS5_HOST")
    relays = {x.strip() for x in env.get("RESIDENTIAL_RELAY_NODES", "").split(",") if x.strip()}
    d = yaml.safe_load(open(profile, encoding="utf-8"))
    proxies = {p["name"]: p for p in d.get("proxies", [])}
    groups = {g["name"]: g for g in d.get("proxy-groups", [])}

    def leaves(name, path=()):
        if name in path: return
        if name in groups:
            g = groups[name]
            if g.get("use"):
                yield ("PROVIDER", name, g["use"])
            for m in g.get("proxies", []):
                yield from leaves(m, path + (name,))
        else:
            yield ("NODE", name, None)

    def res_ok(n):
        if n in relays: return True
        p = proxies.get(n)
        return bool(p) and p.get("type") in ("socks5", "http") and str(p.get("server")) == str(res_host)

    for g in STRICT_GROUPS:
        if g not in groups: fails.append(f"strict group missing: {g}"); continue
        for kind, n, extra in leaves(g):
            if kind == "PROVIDER": fails.append(f"{g}: group {n} pulls airport providers {extra} (dynamic, not residential)")
            elif not res_ok(n): fails.append(f"{g}: option '{n}' does not exit at the residential IP")
    # stray residential-looking proxies that are unreferenced or different host
    for n, p in proxies.items():
        if p.get("type") in ("socks5", "http") and str(p.get("server")) != str(res_host):
            warns.append(f"proxy '{n}' is socks5/http with a different server — make sure no strict path can reach it")

    rules = d.get("rules", [])
    first_broad = next((i for i, r in enumerate(rules) if re.match(r"(RULE-SET,routing-cn-domain|GEOIP,CN|MATCH)", r)), len(rules))
    def target(r):
        parts = r.split(","); return parts[1] if parts[0] == "MATCH" else (parts[2] if len(parts) > 2 else None)
    for i, r in enumerate(rules):
        low = r.lower()
        if r.startswith("AND,"): continue
        dom = low.split(",")[1] if "," in low else ""
        is_li = "linkedin" in dom or dom in ("licdn.com", "lnkd.in")
        is_cl = r.startswith("RULE-SET,claude,") or any(k in low for k in (",anthropic.com,", ",claude.ai,", ",claude.com,", ",clau.de,"))
        is_pay = any(k in low for k in ("rg-paypal", "rg-stripe", "wise.com", "payoneer", "airwallex", "mercury.com"))
        if is_li or is_cl or is_pay:
            t = target(r)
            if t not in STRICT_GROUPS: fails.append(f"rule {i} '{r}' targets non-strict '{t}'")
            if (is_li or is_cl) and i > first_broad: fails.append(f"rule {i} '{r}' is after broad rule #{first_broad}")
    if not any("linkedin.com" in r for r in rules): fails.append("no LinkedIn rule (linkedin.com may redirect to linkedin.cn)")

    dns = d.get("dns", {})
    if "fallback" in dns: fails.append("dns.fallback present (leaks foreign names to fallback resolvers)")
    for ns in dns.get("nameserver", []):
        m = re.match(r"(https|tls|quic)://[^#]+#(.+)$", str(ns))
        if not m: fails.append(f"dns.nameserver '{ns}' is not DoH/DoT routed via a group (#group)")
        elif m.group(2) not in groups: fails.append(f"dns.nameserver group '{m.group(2)}' not found")
    pol = dns.get("nameserver-policy", {}) or {}
    for k in pol:
        if not set(str(k).split(",")) <= {"geosite:cn", "private", "geosite:private"}:
            warns.append(f"nameserver-policy key '{k}' — confirm it is domestic-only")
    if not dns.get("respect-rules"): fails.append("dns.respect-rules must be true")
    if dns.get("ipv6") is not False: warns.append("dns.ipv6 not false (IPv6 path may bypass the intended exit)")

    ob = groups.get("🤖 OpenAI-机场备用")
    if ob and "香港" not in str(ob.get("exclude-filter", "")): fails.append("OpenAI airport backup does not exclude 香港")
    tt = groups.get("🎵 TikTok")
    if tt:
        for m in tt.get("proxies", []):
            g = groups.get(m, {})
            if "香港" in m or "香港" in str(g.get("filter", "")) or m in ("🚀 亚洲·就近", "⭐️ 自动选择", "节点列表"):
                fails.append(f"TikTok option '{m}' can exit in Hong Kong")
    joined = "\n".join(rules)
    for dom in ("chatgpt.com", "openai.com", "claude.ai", "anthropic.com"):
        if f"(NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,{dom})),REJECT" not in joined:
            warns.append(f"no QUIC reject for {dom}")

    for w in warns: print("WARN ", w)
    for f in fails: print("FAIL ", f)
    print(f"\n{'OK' if not fails else 'FAILED'}: {len(fails)} fail, {len(warns)} warn")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
