#!/usr/bin/env python3
"""Static safety checks for a rendered mihomo profile (no network). Group names come from answers.yaml.

 1. Every option reachable from the residential group exits at the single residential IP: a socks5/http proxy
    whose server == RESIDENTIAL_SOCKS5_HOST, or a server-side relay node (answers nodes role residential_relay or
    RESIDENTIAL_RELAY_NODES in values.env). Provider members (use:), DIRECT, other proxies => FAIL.
 2. Claude/Anthropic, LinkedIn and payment rules target the residential group; LinkedIn/Claude before CN/MATCH.
 3. DNS: DoH routed via an existing group (#group), nameserver-policy only cn/private, no fallback,
    respect-rules true, ipv6 false.
 4. ChatGPT airport backup excludes 香港; the ChatGPT group (fallback since v2026.10.17.4) reaches neither DIRECT nor the
    residential group; no group reachable from the residential/ChatGPT groups uses an airport marked
    shared: true (free/public subscriptions). Every group a TikTok rule can reach must be filtered and must not contain
    constraints.tiktok_forbidden_filters (default 香港).
 5. QUIC (UDP 443) reject rules exist for OpenAI and Claude.
 6. AI catalog: every probe host of every AI service first-matches the residential group (or its dedicated group)
    and cannot reach url-test/fallback/load-balance/provider/DIRECT (allow_backup => WARN).
 8. TUN: enabled with dns-hijack any:53 (FAIL if enabled without it; WARN if off).
 7. Pools (url-test/fallback) not referenced by rules directly and not hidden => WARN (UI clutter).
 9. Platform regions (references/platform-regions.yaml): a pool filter or node name reachable from a group that maps
    to an exit country the group's platforms refuse/block => FAIL for AI/ChatGPT groups (and fail_disallow, e.g.
    ₿ 加密 → CN/HK), WARN for the others.
10. Not routed: every not_routed.hosts entry (Polymarket, KYC exchanges incl. gemini.com, CN-excluding frontends)
    must not first-match ₿ 加密, the residential group or ChatGPT — they stay on the default proxy.
11. empty-fallback: every group sets empty-fallback: REJECT (mihomo >= v1.19.27). Missing on a group reachable from
    the residential/ChatGPT groups => FAIL (an empty group would otherwise fall back to COMPATIBLE = DIRECT), else WARN.
12. no-resolve: a RULE-SET of an ipcidr provider (or a classical one) before the final slot must carry no-resolve,
    otherwise every domain reaching it triggers a local DNS lookup (ipcidr => FAIL, classical => WARN). The last
    rule before MATCH (RULE-SET,routing-cn-ip / GEOIP,CN) may resolve on purpose.
13. QUIC by rule set: UDP/443 REJECT for RULE-SET claude and routing-ai-global when those providers exist (WARN).
14. With --providers DIR (scripts/ruleset_snapshot.py): RULE-SETs are evaluated against the real lists in rules 2/6/10,
    and rules that can never match (shadowed by an earlier rule with another target) are listed; a dead rule that
    targets the residential/ChatGPT group => WARN.
Usage: check_invariants.py PROFILE VALUES_ENV [--answers answers.yaml] [--catalog CATALOG] [--providers SNAPDIR]
"""
import argparse, os, re, sys
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from render_profile import load_env
import names as N
import platform_regions as PR

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile"); ap.add_argument("values")
    ap.add_argument("--answers"); ap.add_argument("--catalog", default=os.path.join(HERE, "..", "references", "ai-services.yaml"))
    ap.add_argument("--providers", help="rule-set snapshot dir from scripts/ruleset_snapshot.py (evaluate RULE-SETs for real)")
    a = ap.parse_args()
    from ruleset_snapshot import provider_files, shadowed
    PF = provider_files(a.providers)
    ans = N.load(a.answers); G = ans["group_names"]
    RES, CHAT, BACKUP = G.get("residential"), G.get("chatgpt"), G.get("chatgpt_backup")
    forbidden = ans["constraints"].get("tiktok_forbidden_filters") or ["香港"]
    fails, warns = [], []
    env = load_env(a.values)
    res_host = env.get("RESIDENTIAL_SOCKS5_HOST")
    relays = {x.strip() for x in env.get("RESIDENTIAL_RELAY_NODES", "").split(",") if x.strip()}
    relays |= {n["name"] for n in ans.get("nodes", []) if n.get("role") == "residential_relay"}
    with open(a.profile, encoding="utf-8") as fh:
        d = yaml.safe_load(fh) or {}
    # airports-only profiles have `proxies:` empty (None) — treat every missing section as empty
    proxies = {p["name"]: p for p in (d.get("proxies") or [])}
    groups = {g["name"]: g for g in (d.get("proxy-groups") or [])}
    rules = d.get("rules") or []
    has_res = RES in groups
    if not has_res: warns.append(f"residential group '{RES}' not in profile (ai module off?) — AI/LinkedIn/payment hard rules not enforced")
    if CHAT not in groups: CHAT = RES  # chatgpt module off: OpenAI rides the residential group

    def leaves(name, path=()):
        if name in path: return
        if name in groups:
            g = groups[name]
            if g.get("use"): yield ("PROVIDER", name, g["use"])
            for m in g.get("proxies", []): yield from leaves(m, path + (name,))
        else: yield ("NODE", name, None)
    def res_ok(n):
        if n in relays: return True
        p = proxies.get(n)
        return bool(p) and p.get("type") in ("socks5", "http") and str(p.get("server")) == str(res_host)
    if has_res:
        for kind, n, extra in leaves(RES):
            if kind == "PROVIDER": fails.append(f"{RES}: group {n} pulls airport providers {extra} (dynamic, not residential)")
            elif not res_ok(n): fails.append(f"{RES}: option '{n}' does not exit at the residential IP")
    for n, p in proxies.items():
        if p.get("type") in ("socks5", "http") and str(p.get("server")) != str(res_host):
            warns.append(f"proxy '{n}' is socks5/http with a different server — make sure no strict path can reach it")

    first_broad = next((i for i, r in enumerate(rules) if re.match(r"(RULE-SET,routing-cn-domain|GEOIP,CN|RULE-SET,routing-cn-ip,DIRECT$|MATCH)", r)), len(rules))
    def target(r):
        p = r.split(","); return p[1] if p[0] == "MATCH" else (p[2] if len(p) > 2 else None)
    for i, r in enumerate(rules):
        if r.startswith("AND,") or not has_res: continue
        low = r.lower(); dom = low.split(",")[1] if "," in low else ""
        is_li = "linkedin" in dom or dom in ("licdn.com", "lnkd.in")
        is_cl = r.startswith("RULE-SET,claude,") or dom in ("anthropic.com", "claude.ai", "claude.com", "clau.de")
        is_pay = dom in ("rg-paypal", "rg-stripe", "wise.com", "payoneer.com", "airwallex.com", "mercury.com")
        if is_li or is_cl or is_pay:
            if target(r) != RES: fails.append(f"rule {i} '{r}' targets '{target(r)}', expected '{RES}'")
            if (is_li or is_cl) and i > first_broad: fails.append(f"rule {i} '{r}' is after broad rule #{first_broad}")
    if has_res:
        if not any("linkedin.com" in r for r in rules): fails.append("no LinkedIn rule (linkedin.com may redirect to linkedin.cn)")
        oa = next((i for i, r in enumerate(rules) if r.startswith("RULE-SET,openai,")), None)
        st = next((i for i, r in enumerate(rules) if r.startswith("RULE-SET,rg-stripe,")), None)
        if oa is not None and (st is None or st > oa): fails.append("RULE-SET,rg-stripe must come before RULE-SET,openai (the OpenAI list contains stripe.com)")

    dns = d.get("dns") or {}
    if "fallback" in dns: fails.append("dns.fallback present (leaks foreign names to fallback resolvers)")
    for ns in dns.get("nameserver") or []:
        m = re.match(r"(https|tls|quic)://[^#]+#(.+)$", str(ns))
        if not m: fails.append(f"dns.nameserver '{ns}' is not DoH/DoT routed via a group (#group)")
        elif m.group(2) not in groups: fails.append(f"dns.nameserver group '{m.group(2)}' not found")
        elif has_res and m.group(2) != RES: warns.append(f"dns.nameserver goes via '{m.group(2)}', not '{RES}'")
    for k in (dns.get("nameserver-policy") or {}):
        if not set(str(k).split(",")) <= {"geosite:cn", "private", "geosite:private", "rule-set:routing-cn-domain", "routing-private-domain",
                                         "rule-set:routing-private-domain"}: warns.append(f"nameserver-policy key '{k}' — confirm domestic-only")
        for rs in re.findall(r"(?:rule-set:)?(routing-[a-z-]+)", str(k)):
            if rs not in (d.get("rule-providers") or {}): fails.append(f"nameserver-policy uses rule-set '{rs}' that is not a rule-provider")
    if not dns.get("respect-rules"): fails.append("dns.respect-rules must be true")
    if dns.get("ipv6") is not False: warns.append("dns.ipv6 not false")
    tun = d.get("tun") or {}
    if not tun.get("enable"):
        warns.append("tun.enable is not true — turn TUN on in the client (System Proxy alone lets apps that ignore proxy settings, e.g. CLI tools, bypass the rules)")
    else:
        hij = [str(x) for x in (tun.get("dns-hijack") or [])]
        if not any(h.endswith("any:53") for h in hij): fails.append("tun enabled without dns-hijack any:53 (system DNS would leak around the rules)")
        if not tun.get("auto-route"): warns.append("tun.auto-route is not true")

    shared = {x["name"] for x in ans.get("airports", []) if x.get("shared")}
    def reach_all(name, path=()):
        if name in path or name not in groups: return set()
        acc = {name}
        for m in groups[name].get("proxies", []): acc |= reach_all(m, path + (name,))
        return acc
    for top in (RES, CHAT):
        for gname in (reach_all(top) if top else ()):
            bad = [p for p in groups[gname].get("use", []) if p in shared]
            if bad: fails.append(f"'{gname}' (reachable from '{top}') uses shared/free airport {', '.join(bad)}")
    ob = groups.get(BACKUP)
    if ob and "香港" not in str(ob.get("exclude-filter", "")): fails.append(f"{BACKUP} does not exclude 香港")
    # 4b. the ChatGPT group (select or fallback) never reaches DIRECT or the residential group (AI identity stays separate)
    if CHAT != RES and CHAT in groups:
        cr = reach_all(CHAT)
        if RES in cr: fails.append(f"'{CHAT}' can reach the residential group '{RES}'")
        for gname in cr:
            if "DIRECT" in (groups[gname].get("proxies") or []): fails.append(f"'{gname}' (reachable from '{CHAT}') lists DIRECT")
    tt_targets = {target(r) for r in rules if r.startswith("RULE-SET,rg-tiktok,") or re.match(r"DOMAIN-SUFFIX,(tiktok\.com|tiktokv\.com|capcut\.com),", r)}
    def reach(name, path=()):
        if name in path or name not in groups: return
        yield name
        for m in groups[name].get("proxies", []): yield from reach(m, path + (name,))
    for t in tt_targets:
        for gname in set(reach(t)):
            g = groups[gname]
            if not g.get("use"): continue
            f = str(g.get("filter", ""))
            if not f: fails.append(f"TikTok can reach '{gname}' (unfiltered airport pool, may exit in HK)")
            for tok in forbidden:
                if tok in f or tok in gname: fails.append(f"TikTok can reach '{gname}' (filter '{f}' contains forbidden '{tok}')")
    joined = "\n".join(rules)
    for dom in ("chatgpt.com", "openai.com", "claude.ai", "anthropic.com"):
        if f"(NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,{dom})),REJECT" not in joined: warns.append(f"no QUIC reject for {dom}")

    if has_res and a.catalog and os.path.exists(a.catalog):
        from routing_sim import first_match, resolve, probes_for
        with open(a.catalog, encoding="utf-8") as fh:
            cat = yaml.safe_load(fh)
        ded = {"openai": CHAT}
        for svc in cat["services"]:
            ex = svc["exit"]; allowed = RES if ex == "residential" else ded.get(ex.split(":", 1)[1])
            for h in probes_for(svc):
                m = first_match(rules, h, PF)
                kinds = {k for k, _, _ in resolve(groups, proxies, m["target"])} if m["target"] else {"MISSING"}
                if m["target"] != allowed:
                    fails.append(f"AI {svc['id']}: {h} first-matches rule #{m['index']} -> '{m['target']}', expected '{allowed}'")
                elif kinds & {"AUTO", "PROVIDER", "DIRECT", "MISSING"}:
                    msg = f"AI {svc['id']}: {h} -> '{allowed}' can reach {sorted(kinds & {'AUTO','PROVIDER','DIRECT','MISSING'})}"
                    (warns if svc.get("allow_backup") and "DIRECT" not in kinds else fails).append(msg)

    known = relays | {n for n, p in proxies.items() if p.get("type") in ("socks5", "http") and str(p.get("server")) == str(res_host)} \
        | {c["name"] for c in (ans.get("residential") or {}).get("chains") or []}
    pf, pw = PR.check(groups, G, known_exits=known); fails += pf; warns += pw
    from routing_sim import first_match as _fm
    forbid = {x for x in (G.get("crypto"), RES if has_res else None, CHAT if has_res else None) if x}
    for h in PR.not_routed_hosts():
        m = _fm(rules, h, PF)
        if m["target"] in forbid:
            fails.append(f"not-routed host {h} first-matches rule #{m['index']} '{m['rule']}' -> '{m['target']}' "
                         "(exchanges / prediction markets / CN-excluding frontends stay on the default proxy)")

    # 11. empty-fallback
    strict = set()
    for top in (RES, CHAT):
        if top in groups: strict |= reach_all(top)
    for n, g in groups.items():
        if str(g.get("empty-fallback", "")).upper() != "REJECT":
            msg = f"group '{n}' has no empty-fallback: REJECT (an empty group falls back to COMPATIBLE = DIRECT)"
            (fails if n in strict else warns).append(msg)
    # 12. no-resolve on IP / classical rule sets
    rprov = d.get("rule-providers") or {}
    last = max((i for i, r in enumerate(rules) if not r.startswith("MATCH")), default=-1)
    for i, r in enumerate(rules):
        p = [x.strip() for x in r.split(",")]
        if p[0] != "RULE-SET" or len(p) < 3 or i == last: continue
        beh = str((rprov.get(p[1]) or {}).get("behavior", "")).lower()
        if beh in ("ipcidr", "classical") and "no-resolve" not in p[3:]:
            (fails if beh == "ipcidr" else warns).append(f"rule {i} '{r}': {beh} rule set without no-resolve (forces a local DNS lookup)")
    # 13. QUIC by rule set
    for rs in ("claude", "routing-ai-global"):
        if rs in rprov and f"AND,((NETWORK,UDP),(DST-PORT,443),(RULE-SET,{rs})),REJECT" not in joined:
            warns.append(f"no QUIC reject for RULE-SET,{rs}")
    # 14. dead rules (needs real snapshots)
    if PF:
        for i, r, j, pr, same in shadowed(rules, PF):
            if not same and target(r) in (RES, CHAT):
                warns.append(f"dead rule #{i} '{r}' — shadowed by #{j} '{pr}'")
    targets = {target(r) for r in rules}
    for n, g in groups.items():
        if g.get("type") in ("url-test", "fallback", "load-balance") and not g.get("hidden") and n != CHAT:  # 🤖 ChatGPT: visible fallback by design
            warns.append(f"pool '{n}' is not hidden: true (clutters the UI; FlClash honours hidden in rule mode)")
    for w in warns: print("WARN ", w)
    for f in fails: print("FAIL ", f)
    print(f"\n{'OK' if not fails else 'FAILED'}: {len(fails)} fail, {len(warns)} warn")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
