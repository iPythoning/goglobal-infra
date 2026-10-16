#!/usr/bin/env python3
"""Measure airport nodes from the real local network with an ISOLATED mihomo core.

For every node in the given provider files: latency (x2) and public exit (ip/country/org).
Nodes sharing one exit IP across entries ("一区·直连/AWSJP/...") are safe to put in one
"·稳定" url-test group. Optional --platform NODE... runs TikTok/Netflix/Disney/Gemini region checks.

Never routes through your residential/self-built nodes (only provider files are loaded).
Usage:
  node_probe.py --mihomo ~/mihomo-test/mihomo --provider a.yaml [--provider b.yaml]
                [--interface en0] [--platform '美国一区·直连' ...] [--out probe.json]
--interface binds sockets to the physical NIC so a running TUN client is bypassed.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
API = "http://127.0.0.1:19390"; PX = "http://127.0.0.1:17390"

def api(m, p, body=None, t=15):
    r = urllib.request.Request(API + p, method=m, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=t) as x:
        b = x.read(); return json.loads(b) if b else {}

def curl(args, t=12):
    try:
        return subprocess.run(["curl", "-s", "-x", PX, "--max-time", str(t), "-A", UA, "-H", "Accept-Language: en-US"] + args,
                              capture_output=True, timeout=t + 5).stdout.decode("utf-8", "replace")
    except Exception:
        return ""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mihomo", required=True); ap.add_argument("--provider", action="append", required=True)
    ap.add_argument("--interface"); ap.add_argument("--platform", nargs="*", default=[]); ap.add_argument("--out", default="probe.json")
    a = ap.parse_args()
    work = tempfile.mkdtemp(prefix="ggpr-probe-")
    prov = ""
    for i, p in enumerate(a.provider):
        shutil.copy(p, f"{work}/p{i}.yaml")
        prov += f"  P{i}:\n    type: file\n    path: ./p{i}.yaml\n" + (f"    override: {{additional-prefix: 'P{i}|'}}\n" if i else "")
    cfg = f"""mixed-port: 17390
bind-address: 127.0.0.1
allow-lan: false
external-controller: 127.0.0.1:19390
{('interface-name: ' + a.interface) if a.interface else ''}
mode: rule
log-level: warning
ipv6: false
dns: {{enable: true, ipv6: false, enhanced-mode: redir-host, nameserver: [223.5.5.5, 119.29.29.29]}}
proxy-providers:
{prov}proxy-groups:
- {{name: T, type: select, use: [{', '.join(f'P{i}' for i in range(len(a.provider)))}], exclude-filter: '官网|流量|到期|剩余|Traffic|Expire'}}
rules:
- MATCH,T
"""
    open(f"{work}/c.yaml", "w").write(cfg)
    core = subprocess.Popen([a.mihomo, "-d", work, "-f", f"{work}/c.yaml"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(3)
        names = api("GET", "/proxies/T")["all"]
        out = {"nodes": {}, "platform": {}}
        def prov_of(n):
            m = re.match(r"P(\d+)\|", n); return f"P{m.group(1)}" if m else "P0"
        for n in names:
            ds = []
            for _ in range(2):
                try:
                    ds.append(api("GET", "/providers/proxies/%s/%s/healthcheck?timeout=5000&url=%s" % (prov_of(n), urllib.parse.quote(n, safe=""),
                              urllib.parse.quote("https://www.gstatic.com/generate_204", safe="")), t=10).get("delay"))
                except Exception:
                    ds.append(None)
            rec = {"delay": ds}
            if any(ds):
                api("PUT", "/proxies/T", {"name": n}); time.sleep(0.3)
                t = curl(["https://www.cloudflare.com/cdn-cgi/trace"], 10)
                rec["exit"] = [re.search(r"ip=(\S+)", t).group(1) if "ip=" in t else None, re.search(r"loc=(\S+)", t).group(1) if "loc=" in t else None]
            out["nodes"][n] = rec; print(n, rec, flush=True)
        for n in a.platform:
            if n not in names: print("skip (not found):", n); continue
            api("PUT", "/proxies/T", {"name": n}); time.sleep(0.3); r = {}
            b = curl(["-L", "https://www.tiktok.com/explore"], 15)
            r["tiktok"] = "HK-blocked" if "discontinued operating TikTok in Hong Kong" in b else (re.search(r'"region":"([A-Z]{2})"', b).group(1) if re.search(r'"region":"([A-Z]{2})"', b) else None)
            for tid in ("81280792", "70143836"):
                r["netflix_" + tid] = curl(["-o", "/dev/null", "-w", "%{http_code} %{redirect_url}", "https://www.netflix.com/title/" + tid], 15)
            r["disney"] = curl(["-o", "/dev/null", "-w", "%{http_code}", "https://www.disneyplus.com/"], 15)
            r["gemini"] = curl(["-o", "/dev/null", "-w", "%{http_code} %{redirect_url}", "https://gemini.google.com/app"], 15)
            sp = curl(["-o", "/dev/null", "-w", "%{speed_download}", "https://speed.cloudflare.com/__down?bytes=20000000"], 25)
            try: r["mbps"] = round(float(sp) * 8 / 1e6, 1)
            except ValueError: r["mbps"] = None
            out["platform"][n] = r; print("PLATFORM", n, r, flush=True)
        groups = {}
        for n, rec in out["nodes"].items():
            if rec.get("exit") and rec["exit"][0]: groups.setdefault(tuple(rec["exit"]), []).append(n)
        out["same_exit_groups"] = {f"{k[0]} {k[1]}": v for k, v in groups.items()}
        print("\nSame-exit groups (candidates for ·稳定 filters):")
        for k, v in out["same_exit_groups"].items(): print(" ", k, "<-", ", ".join(v))
        json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1)
    finally:
        core.terminate(); shutil.rmtree(work, ignore_errors=True)

if __name__ == "__main__":
    main()
