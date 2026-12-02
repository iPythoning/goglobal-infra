#!/usr/bin/env python3
"""Interactive setup wizard: interview → answers.yaml (non-secret) + values.env (secrets, mode 600) → profile.

  setup_wizard.py [--out-dir ~/.config/goglobal-proxy]          # interactive (secrets via hidden input)
  setup_wizard.py --answers answers.yaml --values values.env --non-interactive   # just build + check
  setup_wizard.py --recommend no_airport|no_residential|no_vps [--no-open]        # show/open referral links

Steps: 1 airports  2 own VPS / relay nodes (protocol)  3 residential exit  4 exit country per category
       5 modules  6 recommendations for anything missing  7 build_profile.py + check_invariants.py (+ mihomo -t if a core is found)
Private files default to ~/.config/goglobal-proxy (owner-only; see scripts/private.py). CONTROLLER_SECRET/PORT are generated.
Own fresh VPS? Let the agent deploy it with scripts/vps_wizard.py instead of typing node parameters here.
Never echoes secrets; never sends anything anywhere; opening a link always asks first. Exit code != 0 on any failure.
"""
import argparse, getpass, os, platform, shutil, subprocess, sys, tempfile
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import private  # noqa: E402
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
    with open(REC, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    items = [r for r in data.get("recommendations", []) if r.get("type") in NEEDS[need] and not is_placeholder(r.get("url"))]
    items.sort(key=lambda r: NEEDS[need].index(r["type"]))
    if not items:
        out(f"(no recommendations configured for {need} yet — skipping)"); return []
    out("\n" + (data.get("disclosure") or "Referral links from the author."))
    for r in items:
        out(f"  • {r['name']} [{r['type']}] {r.get('display') or r['url']}\n    {r.get('note', '')}")
        for i, step in enumerate(r.get("checklist") or [], 1): out(f"      {i}. {step}")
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

PRESETS = {
    "1": ("只有机场", "最省事：所有国外网站走机场；AI（Claude 等）和 ChatGPT 专线不启用（AI 绝不走机场）。", False, False),
    "2": ("机场 + 美国静态住宅 IP", "AI / LinkedIn / 支付固定走你自己的住宅 IP（经机场美国节点前置连过去）；其余走机场。", False, True),
    "3": ("机场 + VPS + 住宅 IP（完整版）", "再加自建美国 VPS：ChatGPT 走 VPS 固定 IP，住宅 IP 经 VPS 中转更稳。VPS 推荐用 vps_wizard.py 自动部署。", True, True),
    "4": ("自定义", "每一项都单独问。", None, None),
}
WHAT_IS = [
    "机场 = 买来的代理订阅（一条链接），给你很多国家的节点，用来上一般国外网站。",
    "美国静态住宅 IP = 一个固定不变、看起来像美国家庭宽带的 IP，专门给 Claude 等 AI、LinkedIn、支付用，降低风控。",
    "VPS = 一台你自己的美国云服务器，给 ChatGPT 一个固定 IP，也能把住宅 IP 中转得更稳。",
]
CAT_LABELS = {
    "proxy": "一般国外网站（没被其它规则匹配到的）", "google": "Google 搜索 / Gmail / 地图（不含 YouTube）",
    "social": "社媒电商：X / Facebook / Instagram / TikTok / Amazon", "media": "国外视频：YouTube / Netflix / Disney+",
    "telecom": "通讯：Telegram / Discord / Signal / Line", "dev": "开发者：GitHub / Docker / npm / PyPI / 云控制台",
    "crypto": "加密：链上钱包 / RPC / 区块浏览器 / 行情 / DEX 前端（不含交易所、Polymarket）",
}
ALIAS_LABELS = {"spotify": "Spotify 固定在哪个国家（要和你的 Spotify 账号国家一致）", "us_media": "美区专属视频（Hulu / HBO Max / Peacock）用哪个出口"}
SPECIAL_LABELS = {"residential": "🏠 美国住宅 IP", "manual": "🔧 手动选节点", "DIRECT": "直连（不走代理）", "REJECT": "拦截"}

def option_label(a, key):
    pool = next((p for p in a.get("pools", []) if p["key"] == key), None)
    if pool: return pool["name"] + ("（自动挑最快）" if key.startswith("auto") else "")
    return SPECIAL_LABELS.get(key, key)

def choose_exit(a, cat, opts, ask_fn=None, label=None):
    """Plain-language pick: numbered Chinese labels; Enter keeps the recommended (first) option."""
    ask_fn = ask_fn or ask
    print(f"   · {label or CAT_LABELS.get(cat, cat)}")
    for i, k in enumerate(opts, 1): print(f"       {i}) {option_label(a, k)}" + ("  ← 推荐" if i == 1 else ""))
    v = ask_fn("     选编号（回车=推荐）", "1")
    try:
        i = int(v)
        if 1 <= i <= len(opts): return [opts[i - 1]] + [o for o in opts if o != opts[i - 1]]
    except ValueError:
        pass
    print("     无效编号，保留推荐"); return opts

def interview(out_dir, do_open):
    with open(EXAMPLE, encoding="utf-8") as fh:
        a = yaml.safe_load(fh)
    vals = {}
    print("== GoGlobal 代理分流向导（机密只写入本地 values.env，仅本人可读；屏幕上不显示）==")
    print("先说清三个名词：\n  " + "\n  ".join(WHAT_IS))
    print("你属于哪种情况？")
    for k, (name, desc, _, _) in PRESETS.items(): print(f"  {k}) {name} —— {desc}")
    preset = ask("选编号", "1")
    if preset not in PRESETS: print("无效编号，按「自定义」"); preset = "4"
    pname, _, want_nodes, want_res = PRESETS[preset]
    print(f"→ {pname}")
    # 1 airports
    a["airports"] = []
    n = int(ask("1) 你有几个机场订阅（Clash/mihomo 格式的订阅链接）", "1") or 0)
    for i in range(n):
        name = ask(f"   机场 {i+1} 名称（随便起，方便你认）", f"机场{chr(65+i)}"); env = f"AIRPORT_{chr(65+i)}_SUB_URL"
        vals[env] = secret(f"   {name} 订阅链接")
        ap = {"name": name, "env": env, "path": f"./providers/airport-{chr(97+i)}.yaml", "interval": 86400}
        if i: ap["prefix"] = f"{chr(65+i)}|"
        reg = ask("   节点名里写了国家吗？写了就回车；没写就填这份订阅的国家 HK/JP/SG/TW/US/UK/KR", "auto").upper()
        if reg not in ("AUTO", "HK", "JP", "SG", "TW", "US", "UK", "KR"): print("   未知国家，按自动识别处理"); reg = "AUTO"
        if reg != "AUTO": ap["region"] = reg
        if yes("   这是免费/公共（多人共用）订阅吗？是则永不用于 ChatGPT 备用", default=False): ap["shared"] = True
        a["airports"].append(ap)
    if n == 0: recommend("no_airport", do_open=do_open)
    # 2 own nodes
    a["nodes"] = []
    if want_nodes is None or want_nodes:
        if want_nodes:
            print("2) 自建 VPS：推荐让 Agent 用 vps_wizard.py 自动部署并自动把节点写进配置（不用手填）。")
            print("   现在可以先跳过（回答 n），部署完成后运行：python3 scripts/vps_wizard.py apply --name vps1")
        else:
            print("2) 自建 VPS / 中转节点（已有现成参数才填）。协议: " + ", ".join(PROTO_FIELDS))
        while yes("   现在手动添加一个自建节点？", default=False):
            name = ask("   节点显示名", "🇺🇸 US-VPS·Reality"); proto = ask("   协议", "vless-reality")
            if proto not in PROTO_FIELDS: print("   不支持的协议"); continue
            role = ask("   用途 chatgpt(ChatGPT 专线) / residential_relay(服务端已转住宅) / general(普通)", "chatgpt")
            env = ask("   变量前缀(大写字母)", "VPS%d" % (len(a["nodes"]) + 1)).upper()
            for f in PROTO_FIELDS[proto]:
                key = f"{env}_{f.rstrip('*')}"
                vals[key] = secret(f"   {key}") if f.endswith("*") or "PASS" in f else ask(f"   {key}" + ("（服务端配置的 SNI）" if f == "SNI" else ""), {"PORT": "443"}.get(f, ""))
            a["nodes"].append({"name": name, "protocol": proto, "env": env, "role": role, **({"mlkem": True} if proto == "vless-reality" and yes("   服务端 Xray ≥ 26.9.8（要求 X25519MLKEM768）？", False) else {})})
        if not a["nodes"] and want_nodes is None: recommend("no_vps", do_open=do_open)
    # 3 residential
    res = {"enabled": False, "type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": []}
    have_res = want_res if want_res is not None else yes("3) 你有美国静态住宅 IP（SOCKS5/HTTP 账号）或服务端已转住宅的中转吗？", True)
    if have_res and (want_res is None or yes("3) 住宅 IP 账号已经买好了吗？（没买就回答 n，先看购买清单）", True)):
        res["enabled"] = True
        if yes("   有住宅 SOCKS5/HTTP 账号（主机/端口/用户名/密码）？", True):
            res["type"] = ask("   类型 socks5/http", "socks5")
            for f in ("HOST", "PORT", "USER"): vals[f"RESIDENTIAL_SOCKS5_{f}"] = ask(f"   住宅 {f}")
            vals["RESIDENTIAL_SOCKS5_PASS"] = secret("   住宅密码")
            vals["RESIDENTIAL_EXIT_IP"] = ask("   住宅出口公网 IP（用于校验；不知道就回车用主机地址）", vals["RESIDENTIAL_SOCKS5_HOST"])
            vias = [n["name"] for n in a["nodes"] if n["role"] in ("chatgpt", "general")]
            for v in vias:
                if yes(f"   经 {v} 前置连住宅？", True): res["chains"].append({"name": f"🏠 住宅·经{v}", "via": v})
            if not vias and a["airports"]:
                pool = next((p["name"] for p in a["pools"] if p["key"] == "us_all"), a["pools"][0]["name"])
                print(f"   没有自建节点：经机场的「{pool}」节点前置连住宅（出口仍是你的住宅 IP，只是入口用机场）")
                if yes("   这样做？", True): res["chains"].append({"name": "🏠 住宅·经机场美国", "via": pool})
            if not res["chains"] and not any(n["role"] == "residential_relay" for n in a["nodes"]):
                print("   （没有可做前置的线路；住宅 IP 从国内直连通常会被墙 → 先买机场或 VPS，住宅出口暂不启用）"); res["enabled"] = False
    elif have_res or want_res is None:
        recommend("no_residential", do_open=do_open)
    elif not have_res and preset == "1":
        print("3) 只用机场：跳过住宅 IP（以后买了再运行本向导，选 2 或 3）。")
    a["residential"] = res
    # 4 exits per category (presets keep the recommended exits unless the user wants to adjust)
    if preset == "4" or yes("4) 要调整各类网站从哪个国家出去吗？（回车=不调整，用推荐）", False):
        print("4) 每类网站从哪个国家出去：")
        for k, v in a["categories"].items():
            if k in CAT_LABELS and (k != "crypto" or a["modules"].get("crypto")):   # opt-in module: ask only when on
                a["categories"][k] = choose_exit(a, k, [o for o in v if o != "residential" or res["enabled"]] or v)
        pools = [p["key"] for p in a["pools"] if not p["key"].startswith("auto")]
        for k, v in a["aliases"].items():
            a["aliases"][k] = choose_exit(a, k, [v] + [x for x in pools if x != v], label=ALIAS_LABELS.get(k, k))[0]
    # 5 modules
    a["modules"]["ai"] = bool(res["enabled"]); a["modules"]["chatgpt"] = any(n["role"] == "chatgpt" for n in a["nodes"])
    if preset == "4" or yes("5) 要调整启用的功能模块吗？（回车=不调整）", False):
        labels = {"ai": "AI 走住宅 IP（Claude/Gemini 等 + LinkedIn + 支付）", "chatgpt": "ChatGPT 走自建 VPS", "social": "社媒电商分流",
                  "streaming": "国外视频分流", "telecom": "通讯软件分流", "dev": "开发者网站分流",
                  "crypto": "₿ 加密链上工具分流（钱包/RPC/浏览器/行情；不含交易所）", "adblock": "广告拦截（可能误杀）"}
        for k, v in a["modules"].items():
            a["modules"][k] = yes(f"   {labels.get(k, k)}", v)
    if a["modules"].get("ai") and not res["enabled"]:
        print("   AI 模块需要住宅出口（AI 绝不走机场）→ 先关闭，买好住宅 IP 后再开"); a["modules"]["ai"] = False
    if a["modules"].get("chatgpt") and not any(n["role"] == "chatgpt" for n in a["nodes"]):
        print("   ChatGPT 专线需要自建 VPS 节点 → 先关闭（部署 VPS 后 vps_wizard.py apply 会自动打开）"); a["modules"]["chatgpt"] = False
    private.ensure_dir(out_dir)
    ap_ = os.path.join(out_dir, "answers.yaml"); vp = os.path.join(out_dir, "values.env")
    private.private_write(ap_, yaml.safe_dump(a, allow_unicode=True, sort_keys=False))
    vals.update({k: v for k, v in private.generated_secrets().items() if k not in vals})
    private.private_write(vp, "".join(f"{k}={v}\n" for k, v in vals.items()))
    return ap_, vp

from validate import find_mihomo, mihomo_test  # noqa: E402,F401  (shared with validate.py / vps_wizard.py)

def build_and_check(answers, values, out_dir, mihomo=None, fetch_core=False):
    import time
    try:
        gen = private.ensure_generated(values)
        if gen: print(f"已自动生成 {', '.join(gen)} 写入 {values}（不显示值）")
    except ValueError as e:
        if any(k not in private.read_env(values) for k in private.generated_secrets()):
            print(f"失败：{values} 缺少 CONTROLLER_SECRET，且不能自动写入（{e}）。请把 values.env 放到 {private.config_dir()}。"); return 2
    private.ensure_dir(out_dir)
    stamp = time.strftime('%Y%m%d-%H%M%S'); out = os.path.join(out_dir, f"profile.{stamp}.yaml"); i = 1
    while os.path.exists(out):   # never overwrite an earlier profile (two runs in the same second)
        out = os.path.join(out_dir, f"profile.{stamp}-{i}.yaml"); i += 1
    r = subprocess.run([sys.executable, os.path.join(HERE, "build_profile.py"), answers, "--values", values, "-o", out])
    if r.returncode:
        print(f"\n失败：生成配置出错（见上面的 ERROR）。答案在 {answers}，修改后重跑：python3 {os.path.join(HERE, 'setup_wizard.py')} "
              f"--non-interactive --answers {answers} --values {values}"); return r.returncode or 1
    r = subprocess.run([sys.executable, os.path.join(HERE, "check_invariants.py"), out, values, "--answers", answers])
    if r.returncode:
        print(f"\n失败：安全检查没通过（FAIL 行）。配置 {out} 不要导入。"); return r.returncode
    binary = find_mihomo(mihomo, fetch=fetch_core)
    if binary:
        ok, last = mihomo_test(binary, out)
        print(("mihomo -t 通过" if ok else "mihomo -t 失败") + f"：{last[:200]}")
        if not ok: return 3
    else:
        print("mihomo -t：未找到内核（MIHOMO_BIN / --mihomo / 加 --fetch-core 自动下载校验过的测试内核），这一步未执行（not exercised）")
    print(f"\n完成：{out}（只有你能读）。")
    for l in next_steps(answers): print(l)
    return 0

def next_steps(answers_path):
    """What the user re-selects after import — only the groups this profile actually has."""
    with open(answers_path, encoding="utf-8") as fh:
        a = yaml.safe_load(fh)
    G = a.get("group_names") or {}; mods = a.get("modules") or {}; res = a.get("residential") or {}
    nodes = a.get("nodes") or []
    steps = ["下一步：备份客户端当前配置 → 导入这份配置（规则模式；TUN 开、系统代理关，见 references/clients/）。"]
    picks = []
    if mods.get("ai") and res.get("enabled"):
        opts = [c["name"] for c in res.get("chains") or []] + [n["name"] for n in nodes if n.get("role") == "residential_relay"]
        picks.append(f"「{G.get('residential', 'residential')}」选：{opts[0] if opts else '你的住宅线路'}")
    if mods.get("chatgpt") and any(n.get("role") == "chatgpt" for n in nodes):
        picks.append(f"「{G.get('chatgpt', 'ChatGPT')}」选：{next(n['name'] for n in nodes if n.get('role') == 'chatgpt')}")
    if picks:
        steps.append("导入后重新选中：" + "；".join(picks) + "（Clash Verge Rev 可用 scripts/select_nodes.py 自动选）。")
    else:
        steps.append(f"这份配置只用机场：导入后在「{G.get('proxy', '默认代理')}」里选节点即可，其他组保持默认。")
    return steps

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", default=str(private.config_dir()))
    ap.add_argument("--mihomo", help="mihomo binary for the mihomo -t step (default: $MIHOMO_BIN / PATH / cached test core)")
    ap.add_argument("--fetch-core", action="store_true", help="download the pinned, SHA-256-verified mihomo test core if none is found")
    ap.add_argument("--answers"); ap.add_argument("--values"); ap.add_argument("--non-interactive", action="store_true")
    ap.add_argument("--recommend", choices=sorted(NEEDS)); ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    try: sys.stdout.reconfigure(line_buffering=True)
    except AttributeError: pass
    if a.recommend:
        recommend(a.recommend, ask=(lambda p: "n") if a.no_open else input, do_open=not a.no_open); return 0
    if a.non_interactive:
        if not (a.answers and a.values): sys.exit("--non-interactive needs --answers and --values")
        return build_and_check(a.answers, a.values, a.out_dir, a.mihomo, a.fetch_core)
    answers, values = interview(a.out_dir, not a.no_open)
    print(f"已保存问卷 {answers}（非机密）和 {values}（机密，只有你能读）。开始生成并检查配置…")
    return build_and_check(answers, values, a.out_dir, a.mihomo, a.fetch_core)

if __name__ == "__main__":
    sys.exit(main())
