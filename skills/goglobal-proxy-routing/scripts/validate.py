#!/usr/bin/env python3
"""Validate a rendered profile: static invariants, core Go version, then `mihomo -t` in an ISOLATED temp dir
(never the running client's core or directory). Cross-platform; validate.sh is a thin wrapper.

  validate.py PROFILE.yaml VALUES.env [MIHOMO_BIN] [ANSWERS.yaml] [--fetch-core] [--no-mirror]
Core lookup: argument → $MIHOMO_BIN → `mihomo` on PATH → ~/mihomo-test/mihomo → cached pinned test core
(scripts/mihomo_core.py) → with --fetch-core download the pinned core (SHA-256 verified).
Exit: invariants' code on FAIL · 3 = no core (mihomo -t NOT exercised) · 4 = mihomo -t failed · 0 = all passed.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def find_mihomo(explicit=None, fetch=False, no_mirror=False, out=print):
    for c in (explicit, os.environ.get("MIHOMO_BIN"), shutil.which("mihomo"), os.path.expanduser("~/mihomo-test/mihomo")):
        if c and os.path.isfile(c) and os.access(c, os.X_OK): return c
    import mihomo_core
    c = mihomo_core.cached()
    if c: return str(c)
    if fetch:
        try: return str(mihomo_core.fetch_core(no_mirror, out=out))
        except SystemExit as e: out(str(e))
    return None


def go_version(binary):
    import mihomo_core
    line = mihomo_core.version_line(binary)
    m = re.search(r"go(\d+)\.(\d+)", line)
    return line, ((int(m.group(1)), int(m.group(2))) if m else None)


def mihomo_test(binary, profile):
    """mihomo -t in an isolated temp dir. Returns (ok, last line)."""
    work = tempfile.mkdtemp(prefix="ggpr-validate-"); shutil.copy(profile, os.path.join(work, "p.yaml"))
    try:
        r = subprocess.run([binary, "-d", work, "-f", os.path.join(work, "p.yaml"), "-t"], capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return False, "mihomo -t timed out (rule-provider download blocked? retry with a proxy)"
    finally:
        shutil.rmtree(work, ignore_errors=True)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    return r.returncode == 0 and any("test is successful" in l for l in lines), (lines[-1] if lines else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile"); ap.add_argument("values"); ap.add_argument("mihomo", nargs="?"); ap.add_argument("answers", nargs="?")
    ap.add_argument("--fetch-core", action="store_true", help="download the pinned test core if none is found")
    ap.add_argument("--no-mirror", action="store_true")
    a = ap.parse_args(argv)
    try: sys.stdout.reconfigure(line_buffering=True)
    except AttributeError: pass
    answers = a.answers or os.environ.get("ANSWERS") or os.environ.get("GGPR_ANSWERS")
    print("== static invariants")
    cmd = [sys.executable, str(HERE / "check_invariants.py"), a.profile, a.values] + (["--answers", answers] if answers else [])
    r = subprocess.run(cmd)
    if r.returncode: return r.returncode
    binary = find_mihomo(a.mihomo, fetch=a.fetch_core, no_mirror=a.no_mirror)
    if not binary:
        print("mihomo core not found — mihomo -t NOT exercised (pass a core, set MIHOMO_BIN, or add --fetch-core)"); return 3
    line, gv = go_version(binary)
    print(f"== core version (needs go1.26+ build for X25519MLKEM768 Reality)\n{line}")
    if not gv or gv < (1, 26): print("WARN: core is not a go1.26+ build — Reality with support-x25519mlkem768 may fail")
    print("== mihomo -t in an isolated temp dir (rule/proxy providers may be fetched once)")
    ok, last = mihomo_test(binary, a.profile)
    print(("mihomo -t OK: " if ok else "mihomo -t FAILED: ") + last[:300])
    return 0 if ok else 4


if __name__ == "__main__":
    sys.exit(main())
