#!/usr/bin/env python3
"""Progress checkpoint for the staged novice flow (S0–S9). Non-secret only: ~/.config/goglobal-proxy/state.json.

  state.py status                         # where are we, what is next (agents read this first on every resume)
  state.py set S3 verified [--note "..."] # verified | failed | not_exercised | skipped | in_progress | pending
  state.py choose secret_mode=strict os=macOS vps_role=both ...   # non-secret choices
  state.py caps --os macOS --shell yes --files yes --computer-use no --chat-only no
  state.py next                           # print the next stage id + one-line instruction
  state.py reset --yes                    # start over (keeps answers.yaml / values.env)
Secrets are refused (keys/values that look like passwords, tokens, UUIDs, keys, URLs with credentials).
"""
import argparse, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

STAGES = [
    ("S0", "China bootstrap: temporary connectivity (airport/VPN via referral), get the skill (mirror/offline tarball), a reachable agent"),
    ("S1", "Client: install FlClash (or Clash Verge Rev / mobile client), grant OS permissions, target TUN on + System Proxy off"),
    ("S2", "Purchases via references/recommendations.yaml: airport, VPS, static residential IP (human pays; agent opens links after consent)"),
    ("S3", "VPS keys + private config + SSH identity (TOFU fingerprint) + read-only check"),
    ("S4", "Approved deploy (vps_wizard.py deploy --confirm), then read node params over SSH into values.env/answers.yaml"),
    ("S5", "Build profile: build_profile.py -> check_invariants.py -> mihomo -t (validate.sh)"),
    ("S6", "Import into the client, re-select 🏠 residential + 🤖 ChatGPT lines, Rule mode"),
    ("S7", "Automated checks: doctor.sh, tun-check (system exit = residential IP), ChatGPT exit, DNS"),
    ("S8", "IPPure acceptance (https://ippure.com/claude.html): network items green, fingerprint residuals documented"),
    ("S9", "Optional: cfg-hub Cloudflare Worker online subscription"),
]
STATUSES = ("pending", "in_progress", "verified", "failed", "not_exercised", "skipped")
SECRET_OK = {"secret_mode"}
SECRETISH = re.compile(r"(pass|secret|token|uuid|private|pubkey|shortid|sub_url|cookie|key$)", re.I)
VALUE_SECRETISH = re.compile(r"([0-9a-f]{8}-[0-9a-f]{4}-|://|[A-Za-z0-9_-]{32,})")   # no URLs at all: subscription links are secrets


def path():
    return private.config_dir() / "state.json"


def load():
    p = path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"version": 1, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "stages": {}, "choices": {}, "capabilities": {}}


def save(st):
    st["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    private.ensure_layout()
    private.private_write(path(), json.dumps(st, ensure_ascii=False, indent=2) + "\n", backup=False)


def guard(k, v):
    if (str(k) not in SECRET_OK and SECRETISH.search(str(k))) or VALUE_SECRETISH.search(str(v)):
        raise SystemExit(f"refused: '{k}' looks secret — state.json is non-secret only (put secrets in values.env via the wizard)")


def next_stage(st):
    for sid, desc in STAGES:
        s = st["stages"].get(sid, {}).get("status", "pending")
        if s in ("pending", "in_progress", "failed"):
            return sid, desc, s
    return None, "all stages done", "verified"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status"); sp.add_parser("next")
    s = sp.add_parser("set"); s.add_argument("stage", choices=[x for x, _ in STAGES]); s.add_argument("status", choices=STATUSES); s.add_argument("--note", default="")
    c = sp.add_parser("choose"); c.add_argument("pairs", nargs="+")
    k = sp.add_parser("caps")
    for f in ("os", "shell", "files", "computer-use", "chat-only", "agent"):
        k.add_argument("--" + f)
    r = sp.add_parser("reset"); r.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    st = load()
    if a.cmd == "set":
        guard("note", a.note)
        st["stages"][a.stage] = {"status": a.status, "note": a.note, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        save(st)
    elif a.cmd == "choose":
        for p in a.pairs:
            if "=" not in p:
                raise SystemExit(f"use key=value, got {p!r}")
            key, val = p.split("=", 1); guard(key, val); st["choices"][key] = val
        save(st)
    elif a.cmd == "caps":
        for f in ("os", "shell", "files", "computer_use", "chat_only", "agent"):
            v = getattr(a, f)
            if v is not None:
                guard(f, v); st["capabilities"][f] = v
        save(st)
    elif a.cmd == "reset":
        if not a.yes:
            raise SystemExit("add --yes to reset progress (answers.yaml and values.env are kept)")
        st = {"version": 1, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "stages": {}, "choices": {}, "capabilities": {}}
        save(st)
    if a.cmd == "next":
        sid, desc, s = next_stage(st); print(f"{sid or 'DONE'}: {desc}" + (f"  (last: {s})" if sid and s != "pending" else "")); return 0
    print(f"state: {path()}")
    for sid, desc in STAGES:
        e = st["stages"].get(sid, {})
        print(f"  {sid} {e.get('status', 'pending'):13s} {desc[:70]}" + (f" — {e['note']}" if e.get("note") else ""))
    if st["choices"]: print("  choices: " + ", ".join(f"{k}={v}" for k, v in st["choices"].items()))
    if st["capabilities"]: print("  capabilities: " + ", ".join(f"{k}={v}" for k, v in st["capabilities"].items()))
    sid, desc, _ = next_stage(st); print(f"next: {sid or 'DONE'} — {desc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
