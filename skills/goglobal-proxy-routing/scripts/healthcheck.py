#!/usr/bin/env python3
"""Optional daily health check (opt-in): doctor.py + acceptance.py --quick, log in ~/.config/goglobal-proxy/reports/.

  healthcheck.py run                         # one check now; exit 1 if anything failed (desktop notification where available)
  healthcheck.py show-template [--time 09:30]  # the launchd / cron / Task Scheduler entry for this OS (prints only)
  healthcheck.py install [--time 09:30] --confirm   # register the daily job (only after the user said yes)
  healthcheck.py uninstall --confirm

Read-only checks (no settings are changed by the job). Sends a few HTTPS requests per run; never through the residential
group except what acceptance --quick measures (claude.ai / claude.com / api.anthropic.com traces and three DNS-leak probes).
"""
import argparse, datetime as dt, os, plistlib, re, shlex, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import private  # noqa: E402

LABEL = "com.goglobal-proxy.health"
TASK = "goglobal-proxy-health"
CRON_TAG = "# goglobal-proxy-health"


def job_cmd():
    return [sys.executable, str(HERE / "healthcheck.py"), "run"]


def parse_time(t):
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", t or "")
    if not m: raise SystemExit("--time HH:MM (24 h)")
    return int(m.group(1)), int(m.group(2))


def launchd_plist(h, m):
    logs = private.config_dir() / "reports"
    return plistlib.dumps({"Label": LABEL, "ProgramArguments": job_cmd(), "StartCalendarInterval": {"Hour": h, "Minute": m},
                           "StandardOutPath": str(logs / "health-launchd.log"), "StandardErrorPath": str(logs / "health-launchd.log"),
                           "RunAtLoad": False, "EnvironmentVariables": {"GGPR_HOME": str(private.config_dir())}}).decode()


def cron_line(h, m):
    return f"{m} {h} * * * GGPR_HOME={shlex.quote(str(private.config_dir()))} {' '.join(shlex.quote(c) for c in job_cmd())} >/dev/null 2>&1 {CRON_TAG}"


def schtasks_cmd(h, m):
    tr = subprocess.list2cmdline(job_cmd())
    return ["schtasks", "/Create", "/F", "/SC", "DAILY", "/TN", TASK, "/TR", tr, "/ST", f"{h:02d}:{m:02d}"]


def template(platform, h, m):
    if platform == "darwin":
        return f"~/Library/LaunchAgents/{LABEL}.plist:\n" + launchd_plist(h, m) + f"\nload: launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/{LABEL}.plist"
    if platform == "win32":
        return subprocess.list2cmdline(schtasks_cmd(h, m))
    return "crontab line:\n" + cron_line(h, m)


def notify(title, msg):
    try:
        if sys.platform == "darwin":
            subprocess.run(["osascript", "-e", f"display notification {json_str(msg)} with title {json_str(title)}"], timeout=5)
        elif sys.platform.startswith("linux") and os.environ.get("DISPLAY"):
            subprocess.run(["notify-send", title, msg], timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def json_str(s):
    import json
    return json.dumps(s)


def run_once(runner=None, out=print):
    runner = runner or (lambda c: subprocess.run(c, capture_output=True, text=True, timeout=300))
    d = private.ensure_dir(private.config_dir() / "reports")
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    r1 = runner([sys.executable, str(HERE / "doctor.py")])
    r2 = runner([sys.executable, str(HERE / "acceptance.py"), "--quick", "--report-only", "--no-save"])
    fails = [l.strip() for l in (r1.stdout + r2.stdout).splitlines() if "[FAIL]" in l]
    ok = r1.returncode == 0 and r2.returncode == 0
    line = f"{stamp} {'OK' if ok else 'FAIL'} doctor={r1.returncode} acceptance={r2.returncode}" + ("" if ok else " | " + " ; ".join(fails[:6]))
    log = d / "health.log"
    prev = log.read_text(encoding="utf-8") if log.exists() else ""
    private.private_write(log, (prev + line + "\n")[-200_000:], backup=False)
    out(line)
    if not ok: notify("goglobal proxy health", (fails[0] if fails else "a check failed") + " — run doctor.py")
    return 0 if ok else 1


def install(platform, h, m, out=print):
    if platform == "darwin":
        p = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        p.parent.mkdir(parents=True, exist_ok=True); p.write_text(launchd_plist(h, m), encoding="utf-8")
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(p)], capture_output=True)
        subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(p)], check=True)
        out(f"installed {p} (daily {h:02d}:{m:02d})")
    elif platform == "win32":
        subprocess.run(schtasks_cmd(h, m), check=True); out(f"scheduled task {TASK} daily {h:02d}:{m:02d}")
    else:
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
        new = "".join(l + "\n" for l in cur.splitlines() if CRON_TAG not in l) + cron_line(h, m) + "\n"
        subprocess.run(["crontab", "-"], input=new, text=True, check=True); out(f"crontab entry added (daily {h:02d}:{m:02d})")
    return 0


def uninstall(platform, out=print):
    if platform == "darwin":
        p = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(p)], capture_output=True)
        p.unlink(missing_ok=True); out("removed launchd job")
    elif platform == "win32":
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK]); out("removed scheduled task")
    else:
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
        subprocess.run(["crontab", "-"], input="".join(l + "\n" for l in cur.splitlines() if CRON_TAG not in l), text=True, check=True)
        out("removed crontab entry")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("run")
    for n in ("show-template", "install"):
        p = sp.add_parser(n); p.add_argument("--time", default="09:30")
        if n == "install": p.add_argument("--confirm", action="store_true")
    u = sp.add_parser("uninstall"); u.add_argument("--confirm", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "run": return run_once()
    if a.cmd == "show-template":
        print(template(sys.platform, *parse_time(a.time))); return 0
    if not a.confirm:
        print(("Would register:\n" + template(sys.platform, *parse_time(a.time))) if a.cmd == "install" else "Would remove the daily job.")
        print("Opt-in only: re-run with --confirm after the user agreed."); return 2
    return install(sys.platform, *parse_time(a.time)) if a.cmd == "install" else uninstall(sys.platform)


if __name__ == "__main__":
    sys.exit(main())
