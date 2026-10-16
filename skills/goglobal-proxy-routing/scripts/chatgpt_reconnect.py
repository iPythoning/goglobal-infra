#!/usr/bin/env python3
"""ChatGPT / Codex "reconnecting" diagnosis + safe fixes (macOS / Linux / Windows). chatgpt_reconnect.sh is a thin wrapper.
Default = diagnose only. --fix applies the safe local fixes (backup first); --restart-app relaunches the ChatGPT desktop app.

Env: PROXY=http://127.0.0.1:7890  CHATGPT_EXPECTED_IP=<US VPS IPv4>  CONTROLLER=http://127.0.0.1:9090 CONTROLLER_SECRET=…
     PROFILE=<active profile yaml>  CODEX_CONFIG=~/.codex/config.toml
"""
import argparse, os, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netkit  # noqa: E402
from doctor import Report, _trace  # noqa: E402

OPENAI_HOSTS = ("openai", "chatgpt", "oaistatic", "oaiusercontent")
LOCAL_RE = re.compile(r"^\s*[A-Za-z_]*(base_url|proxy|bridge)[A-Za-z_]*\s*=.*?(127\.0\.0\.1|localhost):(\d+)")


def dead_local_lines(text, listening=netkit.port_listening):
    """[(line_no, port)] for Codex config lines that point at a local port nobody listens on."""
    return [(i, int(m.group(3))) for i, l in enumerate(text.splitlines(), 1) if (m := LOCAL_RE.match(l)) and not listening(m.group(3))]


def disable_lines(path, line_nos):
    p = Path(path); bak = p.with_name(p.name + ".bak-reconnect-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(p, bak)
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    for n in line_nos: lines[n - 1] = "# disabled by chatgpt_reconnect: " + lines[n - 1]
    p.write_text("".join(lines), encoding="utf-8")
    return bak


def flush_dns():
    cmds = {"darwin": [["sudo", "dscacheutil", "-flushcache"], ["sudo", "killall", "-HUP", "mDNSResponder"]],
            "win32": [["ipconfig", "/flushdns"]], "linux": [["resolvectl", "flush-caches"]]}.get(sys.platform, [])
    try:
        return all(subprocess.run(c).returncode == 0 for c in cmds) if cmds else False
    except FileNotFoundError:   # e.g. no resolvectl on this Linux
        return False


def run(a, env=os.environ, fetch=netkit.fetch, out=print):
    r = Report(out); P = a.proxy
    r.head(f"1) proxy port reachable: {P}")
    r.ok("proxy answers") if fetch("https://www.gstatic.com/generate_204", proxy=P, timeout=5)[0] == 204 \
        else r.bad("proxy not answering — is the client running (TUN or mixed port)?")
    r.head("2) ChatGPT exit (chatgpt.com/cdn-cgi/trace through the client rules)")
    t = _trace(fetch, url="https://chatgpt.com/cdn-cgi/trace", proxy=P, timeout=10)
    if not t: r.bad("no trace (blocked / timeout)")
    else:
        r.info(f"exit ip={t.get('ip')} loc={t.get('loc')}")
        if t.get("loc") in ("HK", "CN", "MO"): r.bad(f"ChatGPT is exiting in {t.get('loc')} (unsupported) — OpenAI group / backup must exclude 香港")
        else: r.ok(f"region {t.get('loc')}")
        exp = env.get("CHATGPT_EXPECTED_IP")
        if exp: r.ok("matches expected fixed IP") if t.get("ip") == exp else r.bad("not the expected fixed IP (OpenAI group switched to backup?)")
    r.head("3) profile rules (QUIC reject + OpenAI rule-set)")
    prof = env.get("PROFILE")
    if prof and Path(prof).is_file():
        s = Path(prof).read_text(encoding="utf-8")
        r.ok("QUIC/UDP443 reject for chatgpt.com") if "(DST-PORT,443),(DOMAIN-SUFFIX,chatgpt.com)),REJECT" in s else r.bad("missing QUIC reject — UDP/QUIC flaps cause 'reconnecting' loops")
        r.ok("openai rule-set present") if re.search(r"(?m)^- RULE-SET,openai,", s) else r.bad("no openai rule-set")
    else: r.info("set PROFILE=<active profile yaml> to check rules")
    cfg = Path(env.get("CODEX_CONFIG") or Path.home() / ".codex" / "config.toml")
    r.head(f"4) stale local bridge / base_url overrides in {cfg}")
    if cfg.is_file():
        dead = dead_local_lines(cfg.read_text(encoding="utf-8"))
        for n, port in dead: r.bad(f"line {n} points at dead local port {port}")
        if not dead: r.ok("no dead local overrides")
        if dead and a.fix: r.ok(f"commented out (backup {disable_lines(cfg, [n for n, _ in dead]).name})")
    else: r.info("no codex config")
    r.head("5) DNS cache")
    if a.fix: r.ok("DNS cache flushed") if flush_dns() else r.info("could not flush DNS here (needs admin or unsupported OS)")
    else: r.info("run with --fix to flush")
    r.head("6) stale OpenAI connections (only if a controller is available)")
    base = env.get("CONTROLLER")
    if base:
        call = netkit.controller(base, env.get("CONTROLLER_SECRET"))
        st, d = call("GET", "/connections")
        conns = (d or {}).get("connections") or [] if isinstance(d, dict) else []
        ids = [c["id"] for c in conns if any(k in ((c.get("metadata") or {}).get("host") or "") for k in OPENAI_HOSTS)]
        r.info(f"OpenAI connections: {len(ids)}" + ("" if st == 200 else f" (controller status {st})"))
        if a.fix and ids:
            for i in ids: call("DELETE", f"/connections/{i}")
            r.ok("closed OpenAI connections only")
    else: r.info("no CONTROLLER set (FlClash: toggle the profile or reopen the app instead)")
    if a.restart_app:
        r.head("7) restarting the ChatGPT app")
        if sys.platform == "darwin":
            subprocess.run(["osascript", "-e", 'quit app "ChatGPT"']); time.sleep(2); subprocess.run(["open", "-a", "ChatGPT"]); r.ok("relaunched")
        else: r.info("close and reopen the ChatGPT app manually on this OS")
    return 1 if r.fails else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fix", action="store_true"); ap.add_argument("--restart-app", action="store_true")
    ap.add_argument("--proxy", default=os.environ.get("PROXY", "http://127.0.0.1:7890"))
    a = ap.parse_args(argv)
    try: sys.stdout.reconfigure(line_buffering=True, encoding="utf-8")
    except (AttributeError, ValueError): pass
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
