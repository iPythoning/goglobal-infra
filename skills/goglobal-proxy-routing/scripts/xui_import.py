#!/usr/bin/env python3
"""Read-only import of an existing 3x-ui panel's inbounds into answers.yaml + values.env. Never writes to the panel.

  xui_import.py from-db  x-ui.db --host <public IP/domain>            # a COPY of /etc/x-ui/x-ui.db (opened read-only)
  xui_import.py from-api --url https://panel.example:2053/<base> --host <public IP/domain> [--user admin]
                                                                       # password asked hidden; POST /login + GET inbounds list only
  xui_import.py from-ssh --name vps1                                   # reads the panel DB over SSH with sqlite read-only mode
  common: [--role chatgpt|residential_relay|general] [--only REMARK ...] [--prefix XUI] [--write [--answers A --values V]]

Without --write it only prints what it found (no secrets). With --write it merges nodes into answers.yaml and the secrets
into values.env (backups kept), then you rebuild (build_profile.py / setup_wizard). Supported: VLESS+Reality(+Vision), VMess+WS+TLS,
Trojan(TLS), Shadowsocks, Hysteria2. Everything else is listed as skipped. The Reality PRIVATE key is never read into the output.
"""
import argparse, getpass, json, re, sqlite3, sys, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "vps"))
import private  # noqa: E402

FIELDS_SQL = "SELECT remark, enable, listen, port, protocol, settings, stream_settings FROM inbounds"


def rows_from_db(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        return [dict(zip(("remark", "enable", "listen", "port", "protocol", "settings", "stream"), r)) for r in con.execute(FIELDS_SQL)]
    finally:
        con.close()


def rows_from_api(url, user, password, fetch=None):
    import netkit
    fetch = fetch or netkit.fetch
    base = url.rstrip("/")
    st, hdr, body, _ = fetch(base + "/login", method="POST", data=urllib.parse.urlencode({"username": user, "password": password}).encode(),
                             headers={"Content-Type": "application/x-www-form-urlencoded"}, direct=True, follow=False)
    cookie = "; ".join(c.split(";")[0] for k, c in hdr.items() if k.lower() == "set-cookie")
    if st != 200 or '"success":true' not in body.replace(" ", ""):
        raise SystemExit(f"panel login failed (HTTP {st})")
    for path in ("/panel/api/inbounds/list", "/xui/API/inbounds/list"):
        st, _, body, _ = fetch(base + path, headers={"Cookie": cookie, "Accept": "application/json"}, direct=True)
        if st == 200:
            j = json.loads(body)
            return [{"remark": x.get("remark"), "enable": x.get("enable"), "listen": x.get("listen"), "port": x.get("port"),
                     "protocol": x.get("protocol"), "settings": x.get("settings"), "stream": x.get("streamSettings")} for x in j.get("obj") or []]
    raise SystemExit("inbounds list not found (unsupported 3x-ui version?)")


REMOTE_RO = r'''python3 - <<'REMOTE'
import json, sqlite3
con = sqlite3.connect("file:/etc/x-ui/x-ui.db?mode=ro", uri=True)
rows = [dict(zip(("remark","enable","listen","port","protocol","settings","stream"), r)) for r in con.execute("%s")]
print("GG_XUI=" + json.dumps(rows))
REMOTE
''' % FIELDS_SQL


def rows_from_ssh(name):
    import network as net
    conf = net.read_config(net.default_config(name)); key = conf["key"]
    out = net.execute(net.ssh_args(conf, key, net.default_config(name)) + ["bash -s" if conf.get("ssh_user", "root") == "root" else "sudo -n bash -s"],
                      REMOTE_RO, timeout=60)
    m = re.search(r"^GG_XUI=(.*)$", out, re.M)
    if not m: raise SystemExit("could not read /etc/x-ui/x-ui.db over SSH (is 3x-ui installed? python3 present?)")
    return json.loads(m.group(1))


def _j(v):
    if isinstance(v, (dict, list)): return v
    try: return json.loads(v or "{}")
    except ValueError: return {}


def slug(s, i):
    t = re.sub(r"[^A-Z0-9]+", "_", (s or "").upper()).strip("_")
    return (t[:20] or f"IN{i}")


def convert(rows, host, prefix="XUI", role="general", only=None):
    """→ (nodes, values, skipped). Values hold secrets and are never printed."""
    nodes, vals, skipped = [], {}, []
    for i, r in enumerate(rows, 1):
        remark = r.get("remark") or f"inbound{i}"
        if only and remark not in only: continue
        if not r.get("enable", 1):
            skipped.append(f"{remark}: disabled in the panel"); continue
        proto = (r.get("protocol") or "").lower(); st = _j(r.get("stream")); se = _j(r.get("settings"))
        net_, sec = st.get("network", "tcp"), st.get("security", "none")
        clients = se.get("clients") or []
        env = f"{prefix}_{slug(remark, i)}"
        h = host if r.get("listen") in (None, "", "0.0.0.0", "::") else r["listen"]
        base = {f"{env}_HOST": h, f"{env}_PORT": str(r["port"])}
        if proto == "vless" and sec == "reality":
            rs = st.get("realitySettings") or {}; c = clients[0] if clients else {}
            pub = (rs.get("settings") or {}).get("publicKey") or rs.get("publicKey")
            if c.get("flow") not in ("xtls-rprx-vision",):
                skipped.append(f"{remark}: VLESS Reality without xtls-rprx-vision flow (this skill's node template uses Vision)"); continue
            if not (c.get("id") and pub and (rs.get("serverNames") or [None])[0]):
                skipped.append(f"{remark}: Reality inbound missing client id / publicKey / serverNames"); continue
            nodes.append({"name": f"🔧 {remark}", "protocol": "vless-reality", "env": env, "role": role})
            vals.update(base | {f"{env}_UUID": c["id"], f"{env}_SNI": rs["serverNames"][0], f"{env}_REALITY_PUBKEY": pub,
                                f"{env}_REALITY_SHORTID": (rs.get("shortIds") or [""])[0]})
        elif proto == "vmess" and net_ == "ws" and sec == "tls":
            c = clients[0] if clients else {}; ws = st.get("wsSettings") or {}; tls = st.get("tlsSettings") or {}
            nodes.append({"name": f"🔧 {remark}", "protocol": "vmess-ws", "env": env, "role": role})
            vals.update(base | {f"{env}_UUID": c.get("id", ""), f"{env}_SNI": tls.get("serverName") or h, f"{env}_WS_PATH": ws.get("path", "/")})
        elif proto == "trojan" and sec == "tls" and net_ == "tcp":
            c = clients[0] if clients else {}; tls = st.get("tlsSettings") or {}
            nodes.append({"name": f"🔧 {remark}", "protocol": "trojan", "env": env, "role": role})
            vals.update(base | {f"{env}_PASSWORD": c.get("password", ""), f"{env}_SNI": tls.get("serverName") or h})
        elif proto == "shadowsocks":
            nodes.append({"name": f"🔧 {remark}", "protocol": "shadowsocks", "env": env, "role": role})
            pw = se.get("password") or (clients[0].get("password") if clients else "")
            vals.update(base | {f"{env}_CIPHER": se.get("method", "2022-blake3-aes-128-gcm"), f"{env}_PASSWORD": pw})
        elif proto in ("hysteria2", "hysteria"):
            c = clients[0] if clients else {}; tls = st.get("tlsSettings") or {}
            nodes.append({"name": f"🔧 {remark}", "protocol": "hysteria2", "env": env, "role": role})
            vals.update(base | {f"{env}_PASSWORD": c.get("auth") or c.get("password", ""), f"{env}_SNI": tls.get("serverName") or h})
        else:
            skipped.append(f"{remark}: {proto}/{net_}/{sec} not supported by this skill's node templates")
    return nodes, vals, skipped


def write(nodes, vals, answers_path, values_path):
    import yaml
    a = yaml.safe_load(Path(answers_path).read_text(encoding="utf-8")) if Path(answers_path).is_file() else \
        yaml.safe_load((HERE.parent / "templates" / "answers.example.yaml").read_text(encoding="utf-8"))
    have = {n["env"] for n in a.get("nodes") or []}
    a["nodes"] = (a.get("nodes") or []) + [n for n in nodes if n["env"] not in have]
    private.private_write(Path(answers_path), yaml.safe_dump(a, allow_unicode=True, sort_keys=False))
    private.merge_env(Path(values_path), vals)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="src", required=True)
    d = sp.add_parser("from-db"); d.add_argument("db")
    w = sp.add_parser("from-api"); w.add_argument("--url", required=True); w.add_argument("--user", default="admin")
    s = sp.add_parser("from-ssh"); s.add_argument("--name", required=True)
    for p in (d, w, s):
        p.add_argument("--host", help="public address clients use (required for from-db / from-api)")
        p.add_argument("--role", choices=["general", "chatgpt", "residential_relay"], default="general",
                       help="residential_relay ONLY if this inbound's outbound really is your residential IP")
        p.add_argument("--only", action="append"); p.add_argument("--prefix", default="XUI"); p.add_argument("--write", action="store_true")
        p.add_argument("--answers"); p.add_argument("--values")
    a = ap.parse_args(argv)
    if a.src == "from-db": rows = rows_from_db(a.db)
    elif a.src == "from-api": rows = rows_from_api(a.url, a.user, getpass.getpass("3x-ui panel password (hidden): "))
    else:
        rows = rows_from_ssh(a.name)
        if not a.host:
            import network as net
            a.host = net.read_config(net.default_config(a.name))["vps"]
    if not a.host: ap.error("--host is required (the address clients connect to)")
    nodes, vals, skipped = convert(rows, a.host, a.prefix, a.role, a.only)
    print(f"found {len(rows)} inbound(s); importable {len(nodes)}:")
    for n in nodes: print(f"  + {n['name']}  ({n['protocol']}, role {n['role']}, env {n['env']}_*)")
    for x in skipped: print(f"  - skipped {x}")
    if a.role == "residential_relay":
        print("  ! role residential_relay: only correct if the panel routes this inbound out through your static residential IP — verify with "
              "doctor.py --include-residential after import.")
    if not a.write:
        print("dry run — nothing written (secrets not shown). Re-run with --write to merge into answers.yaml + values.env."); return 0
    root = private.ensure_layout()
    write(nodes, vals, a.answers or root / "answers.yaml", a.values or root / "values.env")
    print(f"merged into {a.answers or root / 'answers.yaml'} and {a.values or root / 'values.env'} (backups kept). Next: rebuild the profile "
          "(setup_wizard.py or build_profile.py) and check_invariants.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
