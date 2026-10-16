#!/usr/bin/env python3
"""Interactive setup wizard: interview → answers.yaml (non-secret) + values.env (secrets, mode 600) → profile.

  setup_wizard.py [--out-dir ~/.config/goglobal-proxy]          # interactive (secrets via hidden input)
  setup_wizard.py --answers answers.yaml --values values.env --non-interactive   # just build + check
  setup_wizard.py --recommend no_airport|no_residential|no_vps [--no-open]        # show/open referral links

Steps: 1 airports  2 own VPS / relay nodes (protocol)  3 residential exit  4 exit country per category
       5 modules  6 recommendations for anything missing  7 build_profile.py + check_invariants.py
Never echoes secrets; never sends anything anywhere; opening a link always asks first.
"""
import argparse, getpass, os, platform, subprocess, sys
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REC = os.path.join(ROOT, "references", "recommendations.yaml")
EXAMPLE = os.path.join(ROOT, "templates", "answers.example.yaml")
NEEDS = {"no_airport": ["airport", "vpn"], "no_residential": ["residential-ip", "vps-residential"], "no_vps": ["vps", "vps-residential"]}
PROTO_FIELDS = {
    "vless-reality": ["HOST", "PORT", "UUID*", "SNI", "REALITY_PUBKEY", "REALITY_SHORTID"],
    "vmess-ws": ["HOST", "PORT", "UUID*", "SNI", "WS_PATH"],
    "trojan": ["HOST", "PORT", "PASSWORD*", "SNI"],
    "hysteria2": ["HOST", "PORT", "PASSWORD*", "SNI"],
    "shadowsocks": ["HOST", "PORT", "CIPHER", "PASSWORD*"],
    "socks5": ["HOST", "PORT", "USER", "PASS*"], "http": ["HOST", "PORT", "USER", "PASS*"],
}

def is_placeholder(url):
    u = str(url or "").strip()
    return not u.startswith(("http://", "https://")) or u.upper().startswith("TODO") or "example" in u

def open_url(url):
    sysname = platform.system()
    cmd = ["open", url] if sysname == "Darwin" else (["cmd", "/c", "start", "", url] if sysname == "Windows" else ["xdg-open", url])
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return True
    except OSError:
        return False

def recommend(need, ask=input, do_open=True, out=print):
    """Show referral links for a missing piece; open primary ones only after the user agrees. Returns shown ids."""
    data = yaml.safe_load(open(REC, encoding="utf-8")) or {}
    items = [r for r in data.get("recommendations", []) if r.get("type") in NEEDS[need] and not is_placeholder(r.get("url"))]
    items.sort(key=lambda r: NEEDS[need].index(r["type"]))
    if not items:
        out(f"(no recommendations configured for {need} yet — skipping)"); return []
    out("\n" + (data.get("disclosure") or "Referral links from the author."))
    for r in items:
        out(f"  • {r['name']} [{r['type']}] {r.get('display') or r['url']}\n    {r.get('note', '')}")
    prim = [r for r in items if r.get("primary", True)]
    if do_open and prim and ask(f"在浏览器打开 {', '.join(r['name'] for r in prim)}？[y/N] ").strip().lower() in ("y", "yes"):
        for r in prim:
            out(("opened " if open_url(r["url"]) else "could not open, copy it: ") + r["url"])
    return [r["id"] for r in items]

def ask(prompt, default=None):
    v = input(f"{prompt}" + (f" [{default}]" if default not in (None, "") else "") + ": ").strip()
    return v or (default or "")

def yes(prompt, default=True):
    v = input(f"{prompt} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not v else v in ("y", "yes")

def secret(prompt):
    return getpass.getpass(f"{prompt} (隐藏输入): ")

def interview(out_dir, do_open):
    a = yaml.safe_load(open(EXAMPLE, encoding="utf-8")); vals = {}
    print("== GoGlobal 代理分流向导（机密只写入本地 values.env，权限 600）==")
    # 1 airports
    a["airports"] = []
    n = int(ask("1) 你有几个机场订阅（Clash/mihomo 格式）", "1") or 0)
    for i in range(n):
        name = ask(f"   机场 {i+1} 名称", f"机场{chr(65+i)}"); env = f"AIRPORT_{chr(65+i)}_SUB_URL"
        vals[env] = secret(f"   {name} 订阅链接")
        ap = {"name": name, "env": env, "path": f"./providers/airport-{chr(97+i)}.yaml", "interval": 86400}
        if i: ap["prefix"] = f"{chr(65+i)}|"
        a["airports"].append(ap)
    if n == 0: recommend("no_airport", do_open=do_open)
    # 2 own nodes
    a["nodes"] = []
    print("2) 自建 VPS / 中转节点。协议: " + ", ".join(PROTO_FIELDS))
    while yes("   添加一个自建节点？", default=not a["nodes"]):
        name = ask("   节点显示名", "🇺🇸 US-VPS·Reality"); proto = ask("   协议", "vless-reality")
        if proto not in PROTO_FIELDS: print("   不支持的协议"); continue
        role = ask("   用途 chatgpt(ChatGPT专线+住宅前置) / residential_relay(服务端已转住宅) / general", "chatgpt")
        env = ask("   变量前缀(大写)", "VPS%d" % (len(a["nodes"]) + 1)).upper()
        for f in PROTO_FIELDS[proto]:
            key = f"{env}_{f.rstrip('*')}"
            vals[key] = secret(f"   {key}") if f.endswith("*") or "PASS" in f or "PUBKEY" in f else ask(f"   {key}", {"PORT": "443", "SNI": "www.apple.com"}.get(f, ""))
        a["nodes"].append({"name": name, "protocol": proto, "env": env, "role": role, **({"mlkem": True} if proto == "vless-reality" and yes("   服务端要求 X25519MLKEM768？", False) else {})})
    if not a["nodes"]: recommend("no_vps", do_open=do_open)
    # 3 residential
    res = {"enabled": False, "type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": []}
    if yes("3) 你有美国静态住宅 IP（SOCKS5/HTTP 账号）或服务端已转住宅的中转吗？", True):
        res["enabled"] = True
        if yes("   有住宅 SOCKS5/HTTP 账号（客户端链式）？", True):
            res["type"] = ask("   类型 socks5/http", "socks5")
            for f in ("HOST", "PORT", "USER"): vals[f"RESIDENTIAL_SOCKS5_{f}"] = ask(f"   RESIDENTIAL_SOCKS5_{f}")
            vals["RESIDENTIAL_SOCKS5_PASS"] = secret("   RESIDENTIAL_SOCKS5_PASS")
            vals["RESIDENTIAL_EXIT_IP"] = ask("   住宅出口公网 IP（用于校验）", vals["RESIDENTIAL_SOCKS5_HOST"])
            vias = [n["name"] for n in a["nodes"] if n["role"] in ("chatgpt", "general")]
            for v in vias:
                if yes(f"   经 {v} 前置连住宅？", True): res["chains"].append({"name": f"🏠 住宅·经{v}", "via": v})
            if not vias: print("   （没有可做前置的自建节点；住宅 SOCKS5 直接连接通常会被墙，建议先买一台 VPS）")
    else:
        recommend("no_residential", do_open=do_open)
    a["residential"] = res
    # 4 categories
    print("4) 每类流量的出口（第一个=默认；可选池: " + ", ".join(p["key"] for p in a["pools"]) + ", residential, manual, DIRECT）")
    for k, v in a["categories"].items():
        s = ask(f"   {k}", ",".join(v)); a["categories"][k] = [x.strip() for x in s.split(",") if x.strip()]
    for k, v in a["aliases"].items(): a["aliases"][k] = ask(f"   {k} 固定到哪个池", v)
    # 5 modules
    print("5) 启用哪些模块")
    for k, v in a["modules"].items():
        a["modules"][k] = yes(f"   {k}", v)
    if a["modules"].get("ai") and not res["enabled"]:
        print("   AI 模块需要住宅出口（AI 绝不走机场）→ 先关闭 ai，买好住宅 IP 后再开"); a["modules"]["ai"] = False
    if a["modules"].get("chatgpt") and not any(n["role"] == "chatgpt" for n in a["nodes"]):
        print("   ChatGPT 专线需要 role=chatgpt 的自建节点 → 关闭 chatgpt 模块"); a["modules"]["chatgpt"] = False
    os.makedirs(out_dir, exist_ok=True)
    ap_ = os.path.join(out_dir, "answers.yaml"); vp = os.path.join(out_dir, "values.env")
    with open(ap_, "w", encoding="utf-8") as f: yaml.safe_dump(a, f, allow_unicode=True, sort_keys=False)
    fd = os.open(vp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f: f.write("".join(f"{k}={v}\n" for k, v in vals.items()))
    os.chmod(vp, 0o600)
    print(f"写入 {ap_}（非机密）和 {vp}（机密, 600）")
    return ap_, vp

def build_and_check(answers, values, out_dir):
    import time
    out = os.path.join(out_dir, f"profile.{time.strftime('%Y%m%d-%H%M%S')}.yaml")
    r = subprocess.run([sys.executable, os.path.join(HERE, "build_profile.py"), answers, "--values", values, "-o", out])
    if r.returncode: return r.returncode
    r = subprocess.run([sys.executable, os.path.join(HERE, "check_invariants.py"), out, values, "--answers", answers])
    print(f"\n下一步: bash scripts/validate.sh {out} {values} <go1.26 mihomo>，备份当前配置后导入，并在客户端里重新选中该配置。")
    return r.returncode

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", default=os.path.expanduser("~/.config/goglobal-proxy"))
    ap.add_argument("--answers"); ap.add_argument("--values"); ap.add_argument("--non-interactive", action="store_true")
    ap.add_argument("--recommend", choices=sorted(NEEDS)); ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    if a.recommend:
        recommend(a.recommend, ask=(lambda p: "n") if a.no_open else input, do_open=not a.no_open); return 0
    if a.non_interactive:
        if not (a.answers and a.values): sys.exit("--non-interactive needs --answers and --values")
        os.makedirs(a.out_dir, exist_ok=True); return build_and_check(a.answers, a.values, a.out_dir)
    answers, values = interview(a.out_dir, not a.no_open)
    return build_and_check(answers, values, a.out_dir)

if __name__ == "__main__":
    sys.exit(main())
