#!/usr/bin/env python3
"""Compose a complete mihomo profile from answers.yaml + modules/*.yaml (+ optional values.env).

  build_profile.py ANSWERS.yaml -o profile.template.yaml            # keeps ${PLACEHOLDERS} (safe to share)
  build_profile.py ANSWERS.yaml --values values.env -o profile.yaml  # fully rendered (private, mode 600)

Plugin model: every modules/<id>.yaml contributes rule lines to named slots, rule-providers and the select
groups it owns; answers.yaml decides which modules are on, group names, exits per category, pools, nodes.
Rule targets in modules are {{key}} placeholders: group_names keys, `aliases` keys (pinned to a pool) or
`dns_group`. Slot order below is the first-match order. The AI catalog block (references/ai-services.yaml)
is generated right after the `ai` slot with the same markers assign_ai_routes.py uses.
No network. Never prints secret values.
"""
import argparse, os, re, sys
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from render_profile import render, load_env
from assign_ai_routes import build_rules, BEGIN_G, END_G

# airports[].region: every node of that subscription is treated as this region (the prefix is what pool filters match).
REGIONS = {"HK": "🇭🇰 香港|", "JP": "🇯🇵 日本|", "SG": "🇸🇬 新加坡|", "TW": "🇹🇼 台湾|", "US": "🇺🇸 美国|", "UK": "🇬🇧 英国|", "KR": "🇰🇷 韩国|"}
JUNK = "(?i)官网|流量|到期|剩余|过期|套餐|重置|expire|traffic"
SLOTS = ["hard_top", "chatgpt", "ai", "pre_a", "adblock", "platform_a", "cn_direct", "platform_b", "cn_ip", "tail", "ip_tail", "final"]
RP_EXT = {"mrs": "mrs", "yaml": "yaml", "text": "list"}   # rule_provider_mirror file extension by provider format
MOD_ORDER = ["base", "ai", "chatgpt", "social", "streaming", "telecom", "dev", "crypto", "adblock"]
SPECIAL = {"DIRECT", "REJECT", "REJECT-DROP", "PASS"}
CHATGPT_CHECK_URL = "https://chatgpt.com/cdn-cgi/trace"   # 🤖 ChatGPT fallback health check: tests the real service path
# (module id, group_names key) of the plain select groups, in UI order. Mirrored in worker/src/builder.js.
GROUP_MODULES = (("social", "social"), ("streaming", "media"), ("telecom", "telecom"), ("dev", "dev"), ("crypto", "crypto"), ("adblock", "adblock"))

def load_answers(path):
    a = yaml.safe_load(open(path, encoding="utf-8"))
    a.setdefault("modules", {}); a["modules"]["base"] = True
    return a

def load_modules(a, mod_dir):
    mods = []
    known = {f[:-5] for f in os.listdir(mod_dir) if f.endswith(".yaml")}
    order = MOD_ORDER + sorted(known - set(MOD_ORDER))
    for mid in order:
        if mid not in known: continue
        m = yaml.safe_load(open(os.path.join(mod_dir, mid + ".yaml"), encoding="utf-8"))
        on = a["modules"].get(mid, m.get("default_enabled", False)) or m.get("required")
        if on: mods.append(m)
    for k in a["modules"]:
        if k not in known: sys.exit(f"answers.modules.{k}: no modules/{k}.yaml")
    return mods

def q(s):  # quote a YAML scalar only when needed
    s = str(s)
    return s if re.match(r"^[^\s'\"#:{}\[\],&*!|>%@`][^#:]*$", s) and not s.endswith(" ") else "'" + s.replace("'", "''") + "'"

def node_lines(n):
    P, proto = n["env"], n["protocol"]
    L = [f"- name: {q(n['name'])}"]
    if proto == "vless-reality":
        L += ["  type: vless", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT:-443}}", f"  uuid: ${{{P}_UUID}}", "  network: tcp", "  udp: true",
              "  tls: true", "  flow: xtls-rprx-vision", f"  servername: ${{{P}_SNI:-www.apple.com}}", "  client-fingerprint: chrome", "  reality-opts:",
              f"    public-key: ${{{P}_REALITY_PUBKEY}}", f"    short-id: ${{{P}_REALITY_SHORTID}}"]
        if n.get("mlkem"): L.append("    support-x25519mlkem768: true   # needs a go1.26+ mihomo build")
    elif proto == "vmess-ws":
        L += ["  type: vmess", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT:-443}}", f"  uuid: ${{{P}_UUID}}", "  alterId: 0", "  cipher: auto",
              "  udp: true", "  tls: true", f"  servername: ${{{P}_SNI}}", "  network: ws", "  ws-opts:", f"    path: ${{{P}_WS_PATH:-/}}",
              "    headers:", f"      Host: ${{{P}_SNI}}"]
    elif proto == "trojan":
        L += ["  type: trojan", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT:-443}}", f"  password: ${{{P}_PASSWORD}}", f"  sni: ${{{P}_SNI}}", "  udp: true"]
    elif proto == "hysteria2":
        L += ["  type: hysteria2", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT:-443}}", f"  password: ${{{P}_PASSWORD}}", f"  sni: ${{{P}_SNI}}"]
        if n.get("pin_cert"): L.append(f"  fingerprint: ${{{P}_FINGERPRINT}}   # self-signed server cert pinned by SHA-256 (vps_wizard)")
    elif proto == "shadowsocks":
        L += ["  type: ss", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT}}", f"  cipher: ${{{P}_CIPHER:-2022-blake3-aes-128-gcm}}",
              f"  password: ${{{P}_PASSWORD}}", "  udp: true"]
    elif proto in ("socks5", "http"):
        L += [f"  type: {proto}", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT}}", f"  username: ${{{P}_USER}}", f"  password: ${{{P}_PASS}}"]
    else:
        sys.exit(f"node {n['name']}: unknown protocol {proto}")
    return L

TUN_STACKS = ("mixed", "system", "gvisor")
TUN_NOTE = ("# TUN first, System Proxy OFF: every app (also ones that ignore proxy settings) goes through the rules and DNS is hijacked. "
            "FlClash / Clash Verge Rev drive TUN from their own toggle and may override this block.")
def tun_lines(a):
    """answers.tun {enable, stack, strict_route}; absent = TUN on (stack mixed, strict-route). Mirrored in worker/src/builder.js tunLines()."""
    t = a.get("tun")
    if t is None: t = {}
    if t is False: t = {"enable": False}
    if not isinstance(t, dict): sys.exit("tun: must be a mapping {enable, stack, strict_route} or false")
    en, stack, strict = t.get("enable", True), t.get("stack", "mixed"), t.get("strict_route", True)
    if not isinstance(en, bool) or not isinstance(strict, bool): sys.exit("tun.enable / tun.strict_route must be true or false")
    if stack not in TUN_STACKS: sys.exit(f"tun.stack must be one of {'/'.join(TUN_STACKS)}")
    out = [TUN_NOTE, "tun:", "  enable: " + ("true" if en else "false")]
    if en:
        out += [f"  stack: {stack}", "  auto-route: true", "  auto-detect-interface: true", "  strict-route: " + ("true" if strict else "false"),
                "  dns-hijack:", "  - any:53", "  - tcp://any:53"]
    return out

def build(a, mod_dir=os.path.join(ROOT, "modules"), catalog=os.path.join(ROOT, "references", "ai-services.yaml")):
    mods = load_modules(a, mod_dir); on = {m["id"] for m in mods}
    G = dict(a["group_names"]); pools = {p["key"]: p for p in a.get("pools", [])}
    res = a.get("residential", {}) or {}
    use_res = "ai" in on and res.get("enabled", True)
    if "ai" in on and not use_res: sys.exit("module ai needs residential.enabled: true (AI must never use airports)")
    names = {k: v for k, v in G.items()}
    for k, p in pools.items(): names["pool:" + k] = p["name"]
    for k, pk in (a.get("aliases") or {}).items():
        if pk not in pools: sys.exit(f"aliases.{k}: unknown pool {pk}")
        names[k] = pools[pk]["name"]
    names["dns_group"] = G["residential"] if use_res else G["proxy"]
    if "chatgpt" not in on: names["chatgpt"] = names["dns_group"]
    def opt(x):
        if x in SPECIAL: return x
        if x == "residential":
            if not use_res: return None
            return G["residential"]
        if x == "manual": return G["manual"]
        if x in pools: return pools[x]["name"]
        sys.exit(f"category option '{x}' is not a pool key / residential / manual / DIRECT / REJECT")
    def sub(line):
        def r(m):
            k = m.group(1)
            if k not in names: sys.exit(f"placeholder {{{{{k}}}}} has no group_names/aliases entry")
            return names[k]
        return re.sub(r"\{\{([a-z_:]+)\}\}", r, line)

    out = [l.rstrip("\n") for l in open(os.path.join(ROOT, "templates", "base-settings.yaml"), encoding="utf-8")]
    out = ["# goglobal-proxy-routing · generated by scripts/build_profile.py from answers.yaml + modules/ (" + ", ".join(m["id"] for m in mods) + ")",
           "# Hard rules: AI/LinkedIn/payments only via the residential group; ChatGPT via its dedicated VPS; DNS no fallback."] + [sub(l) for l in out]
    out += tun_lines(a)
    # proxies
    out.append("proxies:")
    for n in a.get("nodes", []): out += node_lines(n)
    relays = [n["name"] for n in a.get("nodes", []) if n.get("role") == "residential_relay"]
    chains = []
    if use_res:
        P = res.get("env", "RESIDENTIAL_SOCKS5")
        for c in res.get("chains", []):
            out += [f"- name: {q(c['name'])}", f"  type: {res.get('type', 'socks5')}", f"  server: ${{{P}_HOST}}", f"  port: ${{{P}_PORT}}",
                    f"  username: ${{{P}_USER}}", f"  password: ${{{P}_PASS}}", "  udp: false", f"  dialer-proxy: {q(c['via'])}"]
            chains.append(c["name"])
        if not chains and not relays: sys.exit("residential: need at least one chain or a residential_relay node")
    providers = [ap["name"] for ap in a.get("airports", [])]
    for ap in a.get("airports", []):
        if ap.get("region") and ap["region"] != "auto" and ap["region"] not in REGIONS:
            sys.exit(f"airport {ap['name']}: region must be auto or one of {'/'.join(REGIONS)}")
    shared = {ap["name"] for ap in a.get("airports", []) if ap.get("shared")}
    chatgpt_node = next((n["name"] for n in a.get("nodes", []) if n.get("role") == "chatgpt"), None)
    # groups
    out.append("proxy-groups:")
    def sel(key, opts, comment, extra=()):
        o = [x for x in (opt(y) for y in opts) if x]
        if not o: sys.exit(f"category {key}: no usable options")
        L = [f"# {comment}", f"- name: {q(G[key])}", "  type: select", "  proxies:"] + [f"  - {q(x)}" for x in o] + list(extra)
        return L
    title = {m["id"]: m.get("title", m["id"]) for m in mods}
    cat = a["categories"]
    out += sel("proxy", cat["proxy"], "总开关 / 漏网之鱼：一般国外网站")
    if use_res:
        out += [BEGIN_G, "# Every AI/LLM service and its dependent domains -> this group. Explicit lines only; never url-test/fallback/airport auto.",
                "# " + title["ai"] + "（只放落地同一个静态住宅 IP 的线路）", f"- name: {q(G['residential'])}", "  type: select", "  proxies:"] \
               + [f"  - {q(x)}" for x in chains + relays] + [END_G]
    if "chatgpt" in on:
        if not chatgpt_node: sys.exit("module chatgpt needs a node with role: chatgpt")
        # v2026.10.17.4: fallback, not select — the dedicated node first, the reviewed airport backup (no HK, no shared
        # airports, never DIRECT/residential) only while the node fails its health check; back to the node when it recovers.
        out += ["# " + title["chatgpt"], f"- name: {q(G['chatgpt'])}", "  type: fallback", "  proxies:", f"  - {q(chatgpt_node)}", f"  - {q(G['chatgpt_backup'])}"] \
               + [f"  url: {CHATGPT_CHECK_URL}", "  interval: 120", "  lazy: false"]
    if "ai" in on: out += sel("google", cat["google"], "Google 全家桶（不含 YouTube）：默认与 Gemini 同一住宅身份")
    for mid, key in GROUP_MODULES:
        if mid not in on: continue
        if key not in G or key not in cat: sys.exit(f"module {mid} needs group_names.{key} and categories.{key} in answers.yaml")
        out += sel(key, cat[key], title[mid])
    out += ["# 手动：全部机场节点 + 自建节点", f"- name: {q(G['manual'])}", "  type: select"]
    gen = [n["name"] for n in a.get("nodes", []) if n.get("role") in ("chatgpt", "general")]
    if gen: out += ["  proxies:"] + [f"  - {q(x)}" for x in gen]
    if providers: out += ["  use:"] + [f"  - {q(p)}" for p in providers] + [f"  exclude-filter: {q(JUNK)}"]
    elif not gen: out += ["  proxies:", "  - DIRECT"]
    out.append("# ---- 底层池（hidden，放最后；规则和上面各组引用它们）----")
    hid = ["  hidden: true"] if a.get("hide_pools", True) else []
    for p in pools.values():
        out += [f"- name: {q(p['name'])}", f"  type: {p.get('type', 'url-test')}"] + hid + ["  use: [" + ", ".join(providers) + "]" if providers else "  proxies: [DIRECT]"]
        if p.get("filter"): out.append(f"  filter: {q(p['filter'])}")
        if p.get("exclude"): out.append(f"  exclude-filter: {q(p['exclude'])}")
        out += ["  url: https://www.gstatic.com/generate_204", f"  interval: {p.get('interval', 300)}"]
        if p.get("type", "url-test") == "url-test": out.append(f"  tolerance: {p.get('tolerance', 50)}")
        out.append("  lazy: true" if p.get("interval", 300) >= 600 else "  lazy: false")
    if "chatgpt" in on:
        cb = a.get("chatgpt_backup", {})
        bu = [p for p in (cb.get("use") or providers) if p not in shared]  # shared/free airports never back up ChatGPT
        out += [f"- name: {q(G['chatgpt_backup'])}", "  type: fallback"] + hid + ["  use: [" + ", ".join(bu) + "]" if bu else "  proxies: [REJECT]"]
        out += [f"  filter: {q(cb.get('filter', '新加坡|日本|美国|台湾'))}", f"  exclude-filter: {q(cb.get('exclude', JUNK + '|家宽|住宅|香港'))}",
                "  url: https://www.gstatic.com/generate_204", "  interval: 600", "  lazy: true"]
    # every group: an empty group (all provider nodes gone / filtered out) rejects instead of mihomo's default COMPATIBLE
    # (= DIRECT, a silent leak to the local IP). Needs mihomo >= v1.19.27 (FlClash 0.9.0 ships v1.19.32).
    gi = out.index("proxy-groups:")
    out[gi:] = [x for l in out[gi:] for x in ([l, "  empty-fallback: REJECT"] if l.startswith("  type: ") else [l])]
    # rules
    out.append("rules:")
    rp = {}
    for m in mods: rp.update(m.get("rule_providers") or {})
    for slot in SLOTS:
        smods = sorted(mods, key=lambda m: (m.get("slot_priority") or {}).get(slot, 50))  # stable: ties keep module order
        lines = [sub(r) for m in smods for r in (m.get("rules") or {}).get(slot, [])]
        lines += [sub(r) for r in ((a.get("custom_rules") or {}).get(slot) or [])]
        out += [f"- {r}" for r in lines]
        if slot == "ai" and use_res and os.path.exists(catalog):
            c = yaml.safe_load(open(catalog, encoding="utf-8"))
            ded = {"openai": names["chatgpt"]}
            blk = build_rules(c, G["residential"], ded, [l for l in out if l.startswith("- ")])
            out += blk.rstrip("\n").split("\n")
            rp.update(c.get("rule_providers") or {})
    out.append("rule-providers:")
    mirror = a.get("rule_provider_mirror")   # e.g. https://<cfg-hub host>/rp/ — pinned last-known-good copies (see worker/README)
    if mirror and not re.match(r"^https://[^/\s]+/(?:[^\s]*/)?$", str(mirror)): sys.exit("rule_provider_mirror must be an https URL ending with /")
    for name, spec in rp.items():
        if mirror and spec.get("url"):
            spec = dict(spec, url=f"{mirror}{name}.{RP_EXT.get(str(spec.get('format', 'yaml')), 'yaml')}")
        out.append(f"  {q(name)}:")
        out += [f"    {k}: {v if isinstance(v, int) else q(v)}" for k, v in spec.items()]
    out.append("proxy-providers:")
    for ap in a.get("airports", []):
        out += [f"  {q(ap['name'])}:", "    type: http", f"    url: ${{{ap['env']}}}", f"    interval: {ap.get('interval', 86400)}",
                f"    path: {ap.get('path', './providers/' + ap['env'].lower() + '.yaml')}"]
        if ap.get("download_via") == "residential" and use_res: out.append(f"    proxy: {q(G['residential'])}")
        out += ["    header:", "      User-Agent:", f"      - {q(ap.get('user_agent', 'clash.meta'))}"]
        pfx = REGIONS.get(ap.get("region"), "") + (ap.get("prefix") or "")
        if pfx: out += ["    override:", f"      additional-prefix: {q(pfx)}"]
        out += ["    health-check:", "      enable: true", "      url: https://www.gstatic.com/generate_204", "      interval: 600", "      lazy: true"]
    if not a.get("airports"): out[-1] = "proxy-providers: {}"
    return "\n".join(out) + "\n"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("answers"); ap.add_argument("--values"); ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--modules-dir", default=os.path.join(ROOT, "modules"))
    ap.add_argument("--force", action="store_true", help="overwrite output (only for templates, never a live profile)")
    a = ap.parse_args()
    text = build(load_answers(a.answers), a.modules_dir)
    if a.values:
        text, missing = render(text, load_env(a.values))
        if missing: sys.exit("ERROR: unresolved placeholders: " + ", ".join(sorted(missing)))
    if os.path.exists(a.output) and not a.force: sys.exit(f"ERROR: {a.output} exists; choose a new name")
    if os.path.exists(a.output): os.remove(a.output)
    fd = os.open(a.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if a.values else 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(text)
    print(f"built -> {a.output}" + (" (rendered, mode 600)" if a.values else " (placeholders kept)") + ". Next: check_invariants.py + mihomo -t")

if __name__ == "__main__":
    main()
