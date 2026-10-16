#!/usr/bin/env python3
"""Own VPS + static residential exit, end to end (stages S2–S5). Agent-run; the user only types secrets locally.

  vps_wizard.py plan      --name vps1                    # what happens next for this VPS (reads state + config; no network)
  vps_wizard.py recommend no_vps|no_residential [--no-open]   # the author's referral links (references/recommendations.yaml)
  vps_wizard.py keygen    --name vps1                    # dedicated ed25519 key in ~/.config/goglobal-proxy/keys/
  vps_wizard.py template  --name vps1 --role both [--vps HOST] [--hy2]   # private JSON skeleton for the user to fill in an editor (strict mode)
  vps_wizard.py intake    --name vps1 [--from-file F | --prompt]          # strict: from that file (then deleted) or hidden TTY prompts
                                                         # convenience mode: pipe JSON to scripts/vps/network.py configure
  vps_wizard.py copy-id|identity|check|tun-check --name vps1             # pass-through to scripts/vps/network.py
  vps_wizard.py deploy    --name vps1 --confirm [--force-existing]       # ONLY after explicit approval of the listed changes
  vps_wizard.py apply     --name vps1 [--params-json F] [--mihomo BIN]   # params over SSH → values.env + answers.yaml → build → check → mihomo -t
  vps_wizard.py rotate    --name vps1 [--port N] [--sni auto|HOST] [--hy2 [--hy2-port N]]   # Reality blocked from China: edit the LOCAL
                                                         # config only (backup kept); then deploy (plan → approval → --confirm) → apply
Roles: residential_relay (all TCP out via the residential SOCKS5 — the "HK relay" pattern), chatgpt (direct fixed-IP Reality line),
both (two inbounds). Hysteria2 (--hy2) is an optional fallback inbound for when Reality is blocked from China.
"""
import argparse, getpass, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "vps"))
import private  # noqa: E402
import network as net  # noqa: E402
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml (China: -i https://pypi.tuna.tsinghua.edu.cn/simple)")
EXAMPLE = HERE.parent / "templates" / "answers.example.yaml"

CHANGES = """Planned server changes (fresh, dedicated VPS only — keep the provider web console open):
  • apt update + full-upgrade, base packages (curl, ufw, fail2ban, nftables, unattended-upgrades …)
  • BBR + TCP tuning (/etc/sysctl.d/98-proxy-tuning.conf)
  • SSH: key-only drop-in (password login OFF; validated with sshd -t, reverted on error)
  • fail2ban (sshd), unattended security upgrades (no auto-reboot)
  • Xray VLESS+Reality+Vision, role {role}: {ports}; SNI {sni}
  • {hy2}
  • ufw: deny incoming except SSH {ssh}/tcp and the ports above
  • state file /etc/goglobal-vps.env (root 600); no HTTP subscription server
Failures can leave partial changes (packages/firewall are not atomically reversible)."""


def cfg_path(name):
    return net.default_config(name)


def prefix(name):
    return re.sub(r"[^A-Z0-9]", "_", name.upper())


def describe(conf, sni="auto (picked by the read-only check)"):
    ports = []
    if conf["role"] != "chatgpt": ports.append(f"relay→residential tcp/{conf['reality_port']}")
    if conf["role"] != "residential_relay": ports.append(f"direct tcp/{conf['direct_port']}")
    return CHANGES.format(role=conf["role"], ports=", ".join(ports), sni=sni, ssh=conf.get("ssh_port", 22),
                          hy2=f"Hysteria2 udp/{conf['hy2_port']} (official installer, self-signed cert pinned by fingerprint)" if conf.get("hy2") else "Hysteria2: off")


def cmd_plan(a):
    p = cfg_path(a.name)
    print(f"VPS '{a.name}': config {'present' if p.exists() else 'missing'} at {p}")
    if not p.exists():
        print("next: buy a VPS (Debian 12/13 or Ubuntu 22.04/24.04, public IPv4) → `keygen` → `template`/`intake` → `copy-id` (if the provider "
              "gave a password) → `identity` → `check` → approval → `deploy --confirm` → `apply`")
        return 0
    conf = net.read_config(p)
    print(describe(conf))
    return 0


def cmd_template(a):
    p = cfg_path(a.name); private.ensure_layout()
    t = Path(str(p).replace("connection.json", "connection.todo.json"))
    key = private.config_dir() / "keys" / f"{a.name}_ed25519"
    sk = {"vps": a.vps or "FILL_IN_VPS_IP", "key": str(key), "role": a.role, "ssh_user": "root", "ssh_port": 22,
          "reality_port": 443, "reality_sni": "auto", "hy2": bool(a.hy2), "hy2_port": 443}
    if a.role == "both": sk["direct_port"] = 8443
    if a.role != "chatgpt" or a.with_residential:
        sk.update({"home_host": "FILL_IN", "home_port": 0, "home_user": "FILL_IN", "home_pass": "FILL_IN", "expected_ip": "FILL_IN"})
    if t.exists(): sys.exit(f"{t} already exists — edit it, then run intake --from-file {t}")
    private.private_write(t, json.dumps(sk, indent=2, ensure_ascii=False) + "\n", backup=False)
    print(f"Wrote a private skeleton (owner-only): {t}\nAsk the user to open it in a text editor, replace every FILL_IN/0 with the "
          f"supplier's values, save, and say \"done\". Then: vps_wizard.py intake --name {a.name} --from-file '{t}'")
    return 0


def cmd_intake(a):
    p = cfg_path(a.name)
    if a.from_file:
        src = Path(a.from_file).expanduser()
        data = json.loads(src.read_text(encoding="utf-8"))
        if any(v in ("FILL_IN", "FILL_IN_VPS_IP", 0) for v in data.values()):
            sys.exit("the file still contains FILL_IN placeholders — ask the user to finish editing it")
    elif a.prompt:
        if not sys.stdin.isatty(): sys.exit("--prompt needs the user's own terminal (hidden input)")
        data = {"vps": input("VPS IP/hostname: ").strip(), "key": input(f"SSH private key path [{private.config_dir() / 'keys' / (a.name + '_ed25519')}]: ").strip()
                or str(private.config_dir() / "keys" / f"{a.name}_ed25519"),
                "role": input("role residential_relay/chatgpt/both [both]: ").strip() or "both",
                "ssh_user": input("SSH user [root]: ").strip() or "root"}
        if data["role"] != "chatgpt" or input("Also chain a residential SOCKS5 through it? [y/N]: ").strip().lower() == "y":
            data["home_host"] = input("Residential proxy host: ").strip(); data["home_port"] = int(input("Residential proxy port: ").strip())
            data["home_user"] = input("Residential proxy username: ").strip(); data["home_pass"] = getpass.getpass("Residential proxy password (hidden): ")
            data["expected_ip"] = input(f"Expected fixed exit IP [{data['home_host']}]: ").strip() or data["home_host"]
        data["hy2"] = input("Add Hysteria2 fallback inbound? [y/N]: ").strip().lower() == "y"
    else:
        sys.exit("choose --from-file (strict, file edited by the user) or --prompt (strict, hidden prompts in the user's terminal); "
                 "convenience mode = the agent pipes JSON to scripts/vps/network.py configure")
    import io
    net.configure(p, io.StringIO(json.dumps(data)), replace=a.replace)
    if a.from_file and not a.keep_file:
        Path(a.from_file).expanduser().unlink(); print("removed the filled-in skeleton (its contents now live only in the private config)")
    return 0


def passthrough(action, a, extra=()):
    argv = [action, "--name", a.name] + list(extra)
    return net.main(argv) or 0


MLKEM_REQUIRED_FROM = (26, 9, 8)   # Xray ≥ 26.9.8 (REALITY 8cdf7bf) rejects ClientHellos without X25519MLKEM768
MLKEM_SERVER_FROM = (25, 0, 0)     # older servers: plain X25519 only — never advertise


def _ver(s, n=3):
    import re as _re
    m = _re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", s or "")
    return tuple(int(x or 0) for x in m.groups())[:n] if m else None


def mlkem_decision(xray_version, client_core=None):
    """Returns (enable, note). Rule: required by the server → on (client must support it);
    otherwise on only when BOTH the server Xray and the user's client core are known to support it."""
    sv = _ver(xray_version)
    cl_ok, cl_note = None, "client core unknown (pass --client-core <the client's mihomo>)"
    if client_core:
        from validate import go_version
        line, gv = go_version(client_core)
        mv = _ver(line)
        cl_ok = bool(gv and gv >= (1, 26) and mv and mv >= (1, 19, 9))
        cl_note = f"client core {line[:60]!r} {'supports' if cl_ok else 'does NOT support'} X25519MLKEM768"
    if sv and sv >= MLKEM_REQUIRED_FROM:
        warn = "" if cl_ok else (" — UPDATE THE CLIENT CORE (latest FlClash / Clash Verge Rev / mihomo ≥1.19.9 built with go1.26+), "
                                 "otherwise the Reality handshake fails")
        return True, f"server Xray {xray_version} REQUIRES X25519MLKEM768 → mlkem on; {cl_note}{warn}"
    if sv and sv >= MLKEM_SERVER_FROM and cl_ok:
        return True, f"server Xray {xray_version} and {cl_note} → mlkem on"
    return False, f"mlkem off (server Xray {xray_version or 'unknown'}; {cl_note})"


def node_entries(name, p, conf, mlkem=False):
    """Translate VPS state into answers.yaml nodes + values.env entries (secrets only in the returned dict)."""
    P = prefix(name); role = p["ROLE"]; host = p.get("SERVER_ADDR") or conf.get("vps")
    nodes, vals = [], {}
    def reality(env, port, sid, label, nrole):
        nodes.append({"name": f"{label}", "protocol": "vless-reality", "env": env, "role": nrole, **({"mlkem": True} if mlkem else {})})
        vals.update({f"{env}_HOST": host, f"{env}_PORT": str(port), f"{env}_UUID": p["XRAY_UUID"], f"{env}_SNI": p["REALITY_SNI"],
                     f"{env}_REALITY_PUBKEY": p["XRAY_PUBLIC_KEY"], f"{env}_REALITY_SHORTID": sid})
    if role in ("residential_relay", "both"):
        reality(f"{P}_RES", p["REALITY_PORT"], p["SHORT_ID_RES"], f"🏠 {name}·住宅中转", "residential_relay")
    if role in ("chatgpt", "both"):
        reality(f"{P}_CG", p["DIRECT_PORT"], p["SHORT_ID_DIRECT"], f"🇺🇸 {name}·ChatGPT", "chatgpt")
        vals["CHATGPT_EXPECTED_IP"] = p.get("VPS_IPV4") or host
    if p.get("HY2") == "1":
        env = f"{P}_HY2"
        nodes.append({"name": f"{'🏠' if role != 'chatgpt' else '🛟'} {name}·Hy2备用", "protocol": "hysteria2", "env": env,
                      "role": "residential_relay" if role != "chatgpt" else "general", "pin_cert": True})
        vals.update({f"{env}_HOST": host, f"{env}_PORT": p["HY2_PORT"], f"{env}_PASSWORD": p["HY2_PASSWORD"], f"{env}_SNI": p["HY2_SNI"],
                     f"{env}_FINGERPRINT": p["HY2_FINGERPRINT"]})
    exit_ip = p.get("EXPECTED_EXIT_IP") or conf.get("expected_ip")
    if exit_ip: vals["RESIDENTIAL_EXIT_IP"] = exit_ip
    chain = None
    if role == "chatgpt" and "home_host" in conf:   # client-side chain: residential SOCKS5 dialed through the ChatGPT line
        vals.update({"RESIDENTIAL_SOCKS5_HOST": conf["home_host"], "RESIDENTIAL_SOCKS5_PORT": str(conf["home_port"]),
                     "RESIDENTIAL_SOCKS5_USER": conf["home_user"], "RESIDENTIAL_SOCKS5_PASS": conf["home_pass"]})
        chain = {"name": f"🏠 住宅·经{name}", "via": f"🇺🇸 {name}·ChatGPT"}
    return nodes, vals, chain, P


def apply_params(name, p, conf, answers_path, values_path, client_core=None):
    ans = yaml.safe_load(open(answers_path, encoding="utf-8")) if Path(answers_path).exists() else yaml.safe_load(open(EXAMPLE, encoding="utf-8"))
    if not Path(answers_path).exists():   # fresh: start from the example without its demo airports/nodes
        ans["airports"] = []; ans["nodes"] = []; ans["residential"]["chains"] = []
    mlkem, note = mlkem_decision(p.get("XRAY_VERSION"), client_core)
    print(note)
    nodes, vals, chain, P = node_entries(name, p, conf, mlkem)
    ans["nodes"] = [n for n in ans.get("nodes", []) if not str(n.get("env", "")).startswith(P + "_")] + nodes
    res = ans.setdefault("residential", {"type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": []})
    res["chains"] = [c for c in res.get("chains", []) if not str(c.get("via", "")).endswith(f"{name}·ChatGPT")] + ([chain] if chain else [])
    has_relay = any(n.get("role") == "residential_relay" for n in ans["nodes"])
    res["enabled"] = bool(has_relay or res["chains"])
    ans.setdefault("modules", {})
    ans["modules"]["ai"] = res["enabled"]
    ans["modules"]["chatgpt"] = any(n.get("role") == "chatgpt" for n in ans["nodes"])
    if not ans.get("airports"):   # no airport yet: pools fall back to DIRECT; keep platform groups usable but warn
        print("note: no airport subscriptions yet — region pools are empty (DIRECT). Add one later with setup_wizard.py or the cfg-hub admin page.")
    private.private_write(answers_path, yaml.safe_dump(ans, allow_unicode=True, sort_keys=False))
    changed = private.merge_env(values_path, vals)
    gen = private.ensure_generated(values_path)
    print(f"answers.yaml: {len(nodes)} node(s) for '{name}' ({', '.join(n['role'] for n in nodes)}); values.env keys set: {len(changed)} "
          f"(+generated {', '.join(gen) or 'none'}); no values printed")
    return ans


def cmd_rotate(a):
    """Runbook steps 2–4 (references/reality-blocked.md): change port / SNI / add Hysteria2 in the local connection.json.
    Touches no server. The identity (UUID, keys, short ids) is kept by the idempotent re-deploy."""
    p = cfg_path(a.name)
    conf = net.read_config(p)
    old = {k: conf.get(k) for k in ("reality_port", "direct_port", "reality_sni", "hy2", "hy2_port")}
    if a.port:
        key = "direct_port" if conf["role"] == "chatgpt" else "reality_port"
        conf[key] = a.port
        if conf["role"] == "chatgpt": conf["reality_port"] = a.port
    if a.direct_port: conf["direct_port"] = a.direct_port
    if a.sni: conf["reality_sni"] = a.sni
    if a.hy2: conf["hy2"] = True
    if a.hy2_port: conf["hy2_port"] = a.hy2_port
    conf = net.validate_config(conf)
    new = {k: conf.get(k) for k in old}
    if new == old:
        print("nothing to change (pass --port / --sni / --hy2)"); return 2
    net.private_write(p, json.dumps(conf, ensure_ascii=False, indent=2) + "\n", overwrite=True)
    print("local config updated (backup kept next to it):")
    for k in old:
        if old[k] != new[k]: print(f"  {k}: {old[k]} → {new[k]}")
    print("\n" + describe(conf))
    print(f"\nnext (the server is NOT changed yet):\n  1. vps_wizard.py check --name {a.name}      # read-only\n"
          f"  2. show the plan above to the user; after an explicit yes: vps_wizard.py deploy --name {a.name} --confirm\n"
          f"  3. vps_wizard.py apply --name {a.name}      # new port/SNI into values.env → new profile → re-import / cfg-hub save\n"
          f"  4. reality_check.py --name {a.name}          # from the China side, bound to the physical interface\n"
          "  The old port stays open in ufw until you remove it (`ufw delete allow <old>/tcp`, with approval).")
    return 0


def cmd_apply(a):
    root = private.ensure_layout()
    answers = Path(a.answers or root / "answers.yaml"); values = Path(a.values or root / "values.env")
    conf_p = cfg_path(a.name)
    conf = net.read_config(conf_p) if conf_p.exists() else {}
    if a.params_json:
        p = json.loads(Path(a.params_json).read_text(encoding="utf-8"))
    else:
        if not conf: sys.exit(f"no private config for '{a.name}' — run intake first")
        with net.Key(conf) as key:
            p = net.params(conf, key, conf_p)
    apply_params(a.name, p, conf, answers, values, client_core=a.client_core)
    import setup_wizard as W
    rc = W.build_and_check(str(answers), str(values), str(root), mihomo=a.mihomo, fetch_core=a.fetch_core)
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    def sub(n, **kw):
        s = sp.add_parser(n, **kw); s.add_argument("--name", default="vps1"); return s
    sub("plan"); sub("keygen"); sub("copy-id"); sub("identity"); sub("check"); sub("tun-check")
    r = sp.add_parser("recommend"); r.add_argument("need", choices=["no_vps", "no_residential", "no_airport"]); r.add_argument("--no-open", action="store_true")
    t = sub("template"); t.add_argument("--role", choices=net.ROLES, default="both"); t.add_argument("--vps"); t.add_argument("--hy2", action="store_true")
    t.add_argument("--with-residential", action="store_true", help="chatgpt role: also chain a residential SOCKS5 client-side")
    i = sub("intake"); i.add_argument("--from-file"); i.add_argument("--prompt", action="store_true"); i.add_argument("--replace", action="store_true")
    i.add_argument("--keep-file", action="store_true")
    d = sub("deploy"); d.add_argument("--confirm", action="store_true"); d.add_argument("--force-existing", action="store_true")
    y = sub("apply"); y.add_argument("--params-json"); y.add_argument("--answers"); y.add_argument("--values"); y.add_argument("--mihomo")
    y.add_argument("--client-core", help="the CLIENT's mihomo core (FlClash/Verge bundled) — decides X25519MLKEM768 (mlkem)")
    y.add_argument("--fetch-core", action="store_true", help="download the pinned test core for mihomo -t if none is found")
    ro = sub("rotate"); ro.add_argument("--port", type=int); ro.add_argument("--direct-port", type=int); ro.add_argument("--sni")
    ro.add_argument("--hy2", action="store_true"); ro.add_argument("--hy2-port", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "rotate": return cmd_rotate(a)
    if a.cmd == "plan": return cmd_plan(a)
    if a.cmd == "recommend":
        import setup_wizard as W
        W.recommend(a.need, ask=(lambda q: "n") if a.no_open else input, do_open=not a.no_open); return 0
    if a.cmd == "template": return cmd_template(a)
    if a.cmd == "intake": return cmd_intake(a)
    if a.cmd == "apply": return cmd_apply(a)
    if a.cmd == "deploy":
        if not a.confirm:
            conf = net.read_config(cfg_path(a.name)); print(describe(conf))
            print("\nShow this to the user, get an explicit yes, then re-run with --confirm."); return 2
        passthrough("deploy", a, ["--confirm"] + (["--force-existing"] if a.force_existing else []))
        print(f"next: vps_wizard.py apply --name {a.name}")
        return 0
    return passthrough(a.cmd, a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as e:
        sys.exit(str(e))
