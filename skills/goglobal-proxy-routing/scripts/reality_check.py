#!/usr/bin/env python3
"""China-side reachability check for a Reality (or Hysteria2) node — run on the user's machine in mainland China.

The test sockets are BOUND TO THE PHYSICAL INTERFACE (en0 / eth0 / Wi-Fi), so they do not go through a running TUN client.
Lesson learned: testing "through" FlClash/Verge in TUN mode silently exits via another node (or the client's own
fake-ip DNS answers), which reports a blocked server as fine — or a fine server as blocked.

  reality_check.py --host 198.51.100.20 --port 443 --sni www.intel.com [--ssh-port 22] [--iface en0] [--hy2-port 443]
  reality_check.py --name vps1            # host/ports/SNI from ~/.config/goglobal-proxy/vps/vps1/connection.json (no secrets read)

Steps: control (a big CN-reachable site) → TCP to the SSH port (IP reachability) → TCP to the Reality port → TLS 1.3 with
the Reality SNI (a probe sees the borrowed site's real certificate) → verdict + runbook step (references/reality-blocked.md).
Read-only: opens a few TCP connections, sends nothing to the server beyond a TLS ClientHello. Exit 0 reachable, 1 blocked, 2 local.
"""
import argparse, ipaddress, json, os, random, re, socket, ssl, struct, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CONTROL = [("www.baidu.com", 443), ("www.qq.com", 443)]
CN_DNS = ["223.5.5.5", "119.29.29.29"]
FAKE_NETS = [ipaddress.ip_network("198.18.0.0/15")]


def physical_iface(cmd=None):
    """Best guess of the physical uplink (not utun/TUN). Returns (name, local_ipv4) — either may be None."""
    run = cmd or (lambda a: subprocess.run(a, capture_output=True, text=True, timeout=5).stdout)
    try:
        if sys.platform == "darwin":
            t = run(["netstat", "-rn", "-f", "inet"])
            for l in t.splitlines():
                f = l.split()
                if len(f) >= 4 and f[0] == "default" and not f[-1].startswith(("utun", "Meta", "lo")):
                    name = f[-1]
                    ip = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", run(["ifconfig", name]))
                    return name, ip.group(1) if ip else None
        elif sys.platform.startswith("linux"):
            t = run(["ip", "-4", "route", "show", "table", "main", "default"])
            m = re.search(r"dev (\S+)", t)
            if m and not re.match(r"(tun|Meta|mihomo|utun)", m.group(1)):
                ip = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", run(["ip", "-4", "addr", "show", m.group(1)]))
                return m.group(1), ip.group(1) if ip else None
        elif sys.platform == "win32":
            t = run(["route", "print", "-4", "0.0.0.0"])
            best = None
            for l in t.splitlines():
                f = l.split()
                if len(f) == 5 and f[0] == "0.0.0.0" and f[1] == "0.0.0.0" and not f[3].startswith("198.18."):
                    if best is None or int(f[4]) < best[1]: best = (f[3], int(f[4]))
            if best: return None, best[0]
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return None, None


def bound_socket(family, kind, iface=None, local_ip=None):
    s = socket.socket(family, kind)
    if iface:
        try:
            if sys.platform == "darwin":
                s.setsockopt(socket.IPPROTO_IP, 25, socket.if_nametoindex(iface))          # IP_BOUND_IF
            elif sys.platform.startswith("linux"):
                s.setsockopt(socket.SOL_SOCKET, 25, iface.encode() + b"\0")               # SO_BINDTODEVICE
        except OSError:
            if not local_ip: raise
            iface = None
    if not iface and local_ip:
        s.bind((local_ip, 0))
    return s


def dns_a(name, server, iface=None, local_ip=None, timeout=3):
    """Minimal A query over UDP to a mainland resolver, bound to the physical interface (avoids the client's fake-ip DNS)."""
    qid = random.randrange(65536)
    q = struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0" + struct.pack(">HH", 1, 1)
    s = bound_socket(socket.AF_INET, socket.SOCK_DGRAM, iface, local_ip); s.settimeout(timeout)
    try:
        s.sendto(q, (server, 53)); data, _ = s.recvfrom(2048)
    finally:
        s.close()
    if struct.unpack(">H", data[:2])[0] != qid: return []
    an = struct.unpack(">H", data[6:8])[0]; i = len(q)
    out = []
    for _ in range(an):
        if data[i] & 0xC0 == 0xC0: i += 2
        else:
            while data[i]: i += data[i] + 1
            i += 1
        t, _, _, ln = struct.unpack(">HHIH", data[i:i + 10]); i += 10
        if t == 1 and ln == 4: out.append(socket.inet_ntoa(data[i:i + 4]))
        i += ln
    return out


def resolve(host, iface, local_ip):
    try:
        ipaddress.ip_address(host); return host
    except ValueError:
        pass
    for srv in CN_DNS:
        try:
            ips = [ip for ip in dns_a(host, srv, iface, local_ip) if not any(ipaddress.ip_address(ip) in n for n in FAKE_NETS)]
            if ips: return ips[0]
        except OSError:
            continue
    return None


def tcp(ip, port, iface, local_ip, timeout=5):
    t0 = time.monotonic()
    s = bound_socket(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, iface, local_ip); s.settimeout(timeout)
    try:
        s.connect((ip, port)); return s, round((time.monotonic() - t0) * 1000), ""
    except socket.timeout:
        s.close(); return None, None, "timeout"
    except OSError as e:
        s.close(); return None, None, ("reset/refused" if e.errno in (54, 61, 104, 111, 10054, 10061) else type(e).__name__ + f" {e.errno}")


def tls(sock, sni, verify=True, timeout=6):
    ctx = ssl.create_default_context()
    if not verify: ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    sock.settimeout(timeout)
    try:
        with ctx.wrap_socket(sock, server_hostname=sni) as t:
            return True, f"{t.version()} ok, certificate valid for {sni}" if verify else f"{t.version()} ok"
    except ssl.SSLCertVerificationError as e:
        return False, f"certificate does NOT match {sni} ({e.verify_message})"
    except socket.timeout:
        return False, "TLS timeout (ClientHello dropped)"
    except (ssl.SSLError, OSError) as e:
        return False, f"TLS failed: {type(e).__name__} {getattr(e, 'reason', '') or e}"


def run(host, port, sni, ssh_port=22, iface=None, local_ip=None, hy2_port=None, control=CONTROL, verify=True, out=print):
    res = {"iface": iface, "local_ip": local_ip, "steps": []}
    def step(name, ok, detail):
        res["steps"].append({"step": name, "ok": ok, "detail": detail}); out(f"  [{'OK' if ok else 'FAIL'}] {name}: {detail}")
    out(f"bound to: {iface or '?'} {('(' + local_ip + ')') if local_ip else ''} — not through the TUN client")
    if not (iface or local_ip):
        res["verdict"] = "local"; res["action"] = "Could not find the physical interface; pass --iface en0 (macOS Wi-Fi) / eth0 / --local-ip."
        out("  " + res["action"]); return res
    ctl_ok = False
    for h, p in control:
        ip = resolve(h, iface, local_ip)
        s, ms, err = tcp(ip, p, iface, local_ip) if ip else (None, None, "no DNS answer")
        if s: s.close(); step(f"control {h}:{p}", True, f"{ms} ms"); ctl_ok = True; break
        step(f"control {h}:{p}", False, err)
    if not ctl_ok:
        res["verdict"] = "local"; res["action"] = "The local network itself is down or the interface guess is wrong — fix that first."
        out("  → " + res["action"]); return res
    ip = resolve(host, iface, local_ip)
    if not ip:
        step("resolve server", False, "no A record via mainland DNS (or only fake-ip)"); res["verdict"] = "dns"
        res["action"] = "Use the VPS IP address directly in the node (values.env *_HOST)."; out("  → " + res["action"]); return res
    s, ms, err = tcp(ip, ssh_port, iface, local_ip)
    ip_ok = bool(s); s and s.close()
    step(f"TCP {ssh_port} (SSH, IP reachability)", ip_ok, f"{ms} ms" if ip_ok else err)
    s, ms, err = tcp(ip, port, iface, local_ip)
    step(f"TCP {port} (Reality port)", bool(s), f"{ms} ms" if s else err)
    if not s:
        if ip_ok:
            res["verdict"], res["action"] = "port", "Port blocked: rotate the Reality port (runbook step 2: vps_wizard.py rotate --port …)."
        else:
            res["verdict"], res["action"] = "ip", ("IP looks blocked (no TCP on SSH or Reality port): add Hysteria2 (step 4) to confirm, "
                                                   "then re-IP / new VPS (step 6). If SSH runs on a non-standard port, pass --ssh-port.")
        out("  → " + res["action"]); return res
    ok, d = tls(s, sni, verify)
    step(f"TLS 1.3 with SNI {sni}", ok, d)
    if not ok:
        res["verdict"], res["action"] = "sni", ("TCP passes but the TLS handshake for this SNI fails: rotate the SNI (step 3: vps_wizard.py rotate "
                                               "--sni auto), and check the server's dest site still serves TLS 1.3 + h2.")
    else:
        res["verdict"], res["action"] = "reachable", ("Reality port + SNI reachable from here. If the client still fails: wrong public key / short id / "
                                                     "UUID, client core too old for X25519MLKEM768 (mlkem), or time skew — not a block.")
    if hy2_port:
        res["hy2_note"] = (f"Hysteria2 udp/{hy2_port}: UDP cannot be verified without the client; test the Hy2 node in the client with TUN "
                           "temporarily OFF for that node only, or from a second device.")
        out("  [..] " + res["hy2_note"])
    out("  → " + res["action"])
    return res


def from_name(name):
    import private
    p = private.config_dir() / "vps" / name / "connection.json"
    conf = json.loads(p.read_text(encoding="utf-8"))
    st = {}
    sp = private.config_dir() / "values.env"
    if sp.is_file():
        vals = private.read_env(sp); P = re.sub(r"[^A-Z0-9]", "_", name.upper())
        st = {"sni": vals.get(f"{P}_RES_SNI") or vals.get(f"{P}_CG_SNI")}
    sni = conf.get("reality_sni") if conf.get("reality_sni", "auto") != "auto" else st.get("sni")
    return {"host": conf["vps"], "port": conf.get("reality_port", 443), "ssh_port": conf.get("ssh_port", 22), "sni": sni,
            "hy2_port": conf.get("hy2_port") if conf.get("hy2") else None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name"); ap.add_argument("--host"); ap.add_argument("--port", type=int, default=443); ap.add_argument("--sni")
    ap.add_argument("--ssh-port", type=int, default=22); ap.add_argument("--hy2-port", type=int); ap.add_argument("--iface"); ap.add_argument("--local-ip")
    ap.add_argument("--control", action="append", help="host:port of a site reachable from mainland China (default www.baidu.com:443, www.qq.com:443)")
    ap.add_argument("--no-verify", action="store_true", help="tests only: skip certificate validation"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.name:
        d = from_name(a.name)
        a.host = a.host or d["host"]; a.sni = a.sni or d["sni"]; a.port = d["port"] if a.port == 443 else a.port
        a.ssh_port = d["ssh_port"] if a.ssh_port == 22 else a.ssh_port; a.hy2_port = a.hy2_port or d["hy2_port"]
    if not a.host or not a.sni: ap.error("need --host and --sni (or --name with a deployed VPS)")
    iface, lip = (a.iface, a.local_ip) if (a.iface or a.local_ip) else physical_iface()
    ctl = [(c.rsplit(":", 1)[0], int(c.rsplit(":", 1)[1])) for c in a.control] if a.control else CONTROL
    r = run(a.host, a.port, a.sni, a.ssh_port, iface, lip, a.hy2_port, control=ctl, verify=not a.no_verify, out=(lambda *_: None) if a.json else print)
    if a.json: print(json.dumps(r, ensure_ascii=False, indent=2))
    return {"reachable": 0, "local": 2}.get(r["verdict"], 1)


if __name__ == "__main__":
    sys.exit(main())
