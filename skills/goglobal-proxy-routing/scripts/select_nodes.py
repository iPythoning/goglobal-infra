#!/usr/bin/env python3
"""S6 node selection through the mihomo external-controller API (Clash Verge Rev, mihomo, or any client that exposes it).
FlClash does not expose a controller by default → follow references/clients/flclash-selection.md (click-through) instead.

  select_nodes.py plan   [--answers A] [--values V] [--controller URL] [--res NAME] [--chatgpt NAME]   # read-only
  select_nodes.py apply  …same…                                                                       # PUT /proxies/<group>, then verify
Picks: residential group → first residential chain, else first residential_relay node; ChatGPT group → first role=chatgpt node.
Candidates whose name maps to an exit country the group's platforms refuse (references/platform-regions.yaml) are
skipped, and `plan` warns when a live selection (followed through nested groups/pools) looks like such an exit.
The controller secret is read from values.env (CONTROLLER_SECRET) or $CONTROLLER_SECRET and never printed.
"""
import argparse, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netkit, private  # noqa: E402
import platform_regions as PR  # noqa: E402
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml -i https://pypi.tuna.tsinghua.edu.cn/simple")


def desired(answers, res=None, chatgpt=None):
    """[(group, node)] the user should have selected after importing this profile."""
    G = answers.get("group_names") or {}; mods = answers.get("modules") or {}
    nodes = answers.get("nodes") or []; r = answers.get("residential") or {}
    out = []
    if mods.get("ai") and r.get("enabled"):
        # chains / relays exit at the residential IP by construction (their names may mention the entry country)
        opts = [c["name"] for c in r.get("chains") or []] + [n["name"] for n in nodes if n.get("role") == "residential_relay"]
        pick = res or (opts[0] if opts else None)
        if pick: out.append((G["residential"], pick))
    if mods.get("chatgpt"):
        cg = PR.allowed_nodes("chatgpt", [n["name"] for n in nodes if n.get("role") == "chatgpt"])
        pick = chatgpt or (cg[0] if cg else None)
        if pick: out.append((G["chatgpt"], pick))
    return out


def leaf(px, name, depth=0):
    """Follow a live group's `now` through nested groups / url-test pools to the node actually in use."""
    g = px.get(name) or {}
    if depth > 8 or not g.get("all") or not g.get("now"): return name
    return leaf(px, g["now"], depth + 1)


def region_warnings(px, G, known=()):
    """[(group, node, codes)] for live selections whose node name maps to an exit the group must avoid."""
    out = []
    for key in (PR.load().get("groups") or {}):
        g = G.get(key)
        if not g or g not in px or not px[g].get("now"): continue
        n = leaf(px, g)
        if n in known: continue
        hit = sorted(PR.countries(n, node=True) & PR.disallow(key)[0])
        if hit: out.append((g, n, hit))
    return out


def plan(call, wanted, G=None, known=()):
    """Compare with the live controller. Returns (rows, problems); rows = (group, now, want, action)."""
    st, d = call("GET", "/proxies")
    if st != 200 or not isinstance(d, dict):
        return [], [f"controller not reachable or unauthorized (HTTP {st}) — is external-controller enabled in the client?"]
    px = d.get("proxies") or {}; rows, problems = [], []
    for g, want in wanted:
        if g not in px: problems.append(f"group '{g}' not in the running config — import/apply the new profile first"); continue
        allv = px[g].get("all") or []
        if want not in allv: problems.append(f"'{want}' is not an option of '{g}' (options: {', '.join(allv[:8])})"); continue
        now = px[g].get("now")
        rows.append((g, now, want, "keep" if now == want else "select"))
    for g, n, hit in region_warnings(px, G or {}, known):
        print(f"  [WARN] {g}: live node '{n}' looks like a {'/'.join(hit)} exit — the platforms of this group refuse/block it there "
              f"(references/platform-regions.md); pick another node")
    return rows, problems


def apply(call, rows):
    done = []
    for g, now, want, action in rows:
        if action != "select": continue
        st, _ = call("PUT", f"/proxies/{netkit.q(g)}", {"name": want})
        if st not in (200, 204): raise SystemExit(f"PUT /proxies/{g} failed (HTTP {st})")
        st, d = call("GET", f"/proxies/{netkit.q(g)}")
        if not isinstance(d, dict) or d.get("now") != want: raise SystemExit(f"'{g}' did not switch to '{want}'")
        done.append(g)
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["plan", "apply"])
    ap.add_argument("--answers"); ap.add_argument("--values"); ap.add_argument("--controller")
    ap.add_argument("--res"); ap.add_argument("--chatgpt")
    a = ap.parse_args(argv)
    root = private.config_dir()
    ans_p = Path(a.answers or root / "answers.yaml"); val_p = Path(a.values or root / "values.env")
    answers = yaml.safe_load(ans_p.read_text(encoding="utf-8"))
    vals = private.read_env(val_p) if val_p.exists() else {}
    base = a.controller or os.environ.get("CONTROLLER") or f"http://127.0.0.1:{vals.get('CONTROLLER_PORT', '9090')}"
    call = netkit.controller(base, os.environ.get("CONTROLLER_SECRET") or vals.get("CONTROLLER_SECRET"))
    wanted = desired(answers, a.res, a.chatgpt)
    if not wanted:
        print("nothing to select: this profile has no residential / ChatGPT line (airports only — pick a node in the default group)"); return 0
    known = {n["name"] for n in answers.get("nodes") or [] if n.get("role") == "residential_relay"} | \
            {c["name"] for c in (answers.get("residential") or {}).get("chains") or []}
    rows, problems = plan(call, wanted, answers.get("group_names") or {}, known)
    for p in problems: print(f"  [FAIL] {p}")
    for g, now, want, action in rows: print(f"  {g}: now={now!r} → want={want!r} [{action}]")
    if problems: return 1
    if a.cmd == "plan":
        print("read-only plan. Run `select_nodes.py apply` after the user agrees."); return 0
    done = apply(call, rows)
    print(f"selected {len(done)} group(s); verified via GET /proxies. (Selections persist: profile.store-selected = true)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
