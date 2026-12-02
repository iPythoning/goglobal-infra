#!/usr/bin/env python3
"""Platform / exit-region table (references/platform-regions.yaml): which exit countries each group must avoid.

  platform_regions.py classify NAME...                  # country codes a node / pool name maps to
  platform_regions.py check PROFILE.yaml [--answers A]  # same report check_invariants.py prints (no network)
  platform_regions.py show                              # groups → disallowed exits, informational lists

Country detection is by name only (what the airport claims). The platform sees the real exit IP: confirm with
node_probe.py --platform and acceptance.py. The informational section (prediction markets / exchanges) is never
turned into routing — follow each platform's terms and your local law.
"""
import argparse, os, re, sys
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
DEFAULT = os.path.join(ROOT, "references", "platform-regions.yaml")
_CACHE = {}


def load(path=None):
    path = path or DEFAULT
    if path not in _CACHE:
        with open(path, encoding="utf-8") as fh: _CACHE[path] = yaml.safe_load(fh)
    return _CACHE[path]


def _matchers(data):
    out = []
    for cc, t in (data.get("country_tokens") or {}).items():
        names = [n.lower() for n in t.get("names") or []]
        codes = [c.lower() for c in t.get("codes") or []]
        rx = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, codes)) + r")(?![a-z])") if codes else None
        out.append((cc, names, rx))
    return out


_EXIT = re.compile(r"([^\s·|/\\→>]*?)\s*(?:出口|落地)")
_ENTRY = re.compile(r"[^\s·|/\\→>]*?(?:中转|入口|转发)|(?i:\b(?:relay|via|entry)\b[^\s·|]*)")


def node_exit_text(name):
    """Part of a node name that describes the EXIT: '🇺🇸 HK中转·美国出口' → '美国'. Entry/relay segments are dropped."""
    s = str(name); m = _EXIT.search(s)
    if m and m.group(1): return m.group(1)
    return _ENTRY.sub(" ", s)


def countries(text, data=None, node=False):
    """Set of country codes whose tokens appear in a pool filter regex, or (node=True) in a node name's exit part."""
    if not text: return set()
    if node: text = node_exit_text(text)
    s = str(text).lower(); data = data or load(); found = set()
    for cc, names, rx in _matchers(data):
        if any(n in s for n in names) or (rx and rx.search(s)): found.add(cc)
    return found


def disallow(key, data=None):
    """(disallowed set, severity) for a group_names key; unknown keys get the baseline only."""
    data = data or load(); g = (data.get("groups") or {}).get(key) or {}
    return set(data.get("baseline_disallow") or []) | set(g.get("disallow") or []), g.get("severity", "warn")


def hard_disallow(key, data=None):
    """Countries that FAIL even in a warn-severity group (groups.<key>.fail_disallow, e.g. ₿ 加密 → CN/HK)."""
    data = data or load(); g = (data.get("groups") or {}).get(key) or {}
    return set(g.get("fail_disallow") or [])


def not_routed_hosts(data=None):
    """Hosts that must never first-match ₿ 加密 / residential / ChatGPT (exchanges, prediction markets, CN-excluding frontends)."""
    data = data or load()
    return list((data.get("not_routed") or {}).get("hosts") or [])


def allowed_nodes(key, names, data=None):
    """Filter candidate node names for a group: drop names that map to a disallowed exit country."""
    bad, _ = disallow(key, data)
    return [n for n in names if not (countries(n, data, node=True) & bad)]


def pool_countries(g, data=None):
    """Countries an airport pool (use: + filter/exclude-filter) can exit in by name. None = unfiltered (anything)."""
    f = g.get("filter")
    if not f: return None
    return countries(f, data) - countries(g.get("exclude-filter", ""), data)


def check(groups, G, data=None, known_exits=()):
    """groups: {name: proxy-group dict} of a rendered profile; G: answers group_names; known_exits: node names whose
    exit is known not to be the name's country (residential relays / chains → the residential IP). Returns (fails, warns) for groups whose reachable pools/nodes map to a disallowed exit country."""
    data = data or load(); fails, warns, seen = [], [], set()
    def reach(name, path=()):
        if name in path or name not in groups: return set()
        acc = {name}
        for m in groups[name].get("proxies") or []: acc |= reach(m, path + (name,))
        return acc
    def leaves(name, path=()):
        if name in path: return
        if name in groups:
            for m in groups[name].get("proxies") or []: yield from leaves(m, path + (name,))
        elif name not in ("DIRECT", "REJECT", "REJECT-DROP", "PASS"): yield name
    for key in (data.get("groups") or {}):
        top = G.get(key)
        if not top or top not in groups: continue
        bad, sev = disallow(key, data); hard = hard_disallow(key, data)
        def sink_for(hit): return fails if sev == "fail" or set(hit) & hard else warns
        for gname in sorted(reach(top)):
            g = groups[gname]
            if not g.get("use"): continue
            pc = pool_countries(g, data)
            if pc is None:
                if sev == "fail" or hard: fails.append(f"platform-regions: '{top}' can reach unfiltered airport pool '{gname}' (may exit in {'/'.join(sorted(bad))})")
                continue
            hit = sorted(pc & bad)
            if hit and (gname, tuple(hit)) in seen: continue
            seen.add((gname, tuple(hit)))
            if hit: sink_for(hit).append(f"platform-regions: '{top}' can reach pool '{gname}' that exits in {'/'.join(hit)} — refused/blocked there (references/platform-regions.md)")
        for n in sorted(set(leaves(top)) - set(known_exits)):
            hit = sorted(countries(n, data, node=True) & bad)
            if hit: sink_for(hit).append(f"platform-regions: '{top}' option '{n}' looks like a {'/'.join(hit)} exit — refused/blocked there (references/platform-regions.md)")
    return fails, warns


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["classify", "check", "show"]); ap.add_argument("args", nargs="*")
    ap.add_argument("--answers"); ap.add_argument("--table", default=DEFAULT)
    a = ap.parse_args(argv)
    try: sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError): pass
    data = load(a.table)
    if a.cmd == "classify":
        for n in a.args: print(f"{n}\t{','.join(sorted(countries(n, data, node=True))) or '?'}")
        return 0
    if a.cmd == "show":
        print(f"checked {data.get('checked')}; baseline disallow {data.get('baseline_disallow')}")
        for k, g in data["groups"].items(): print(f"  {k:15} [{g.get('severity')}] avoid {' '.join(sorted(disallow(k, data)[0]))}")
        print("informational only (no routing; follow platform terms and local law):")
        for k, p in (data.get("informational") or {}).items(): print(f"  {p['name']}: {p['source']}")
        return 0
    if not a.args: ap.error("check needs PROFILE.yaml")
    sys.path.insert(0, HERE); import names as N
    G = N.load(a.answers)["group_names"]
    with open(a.args[0], encoding="utf-8") as fh: d = yaml.safe_load(fh) or {}
    ans = N.load(a.answers)
    known = {n["name"] for n in ans.get("nodes") or [] if n.get("role") == "residential_relay"} | \
            {c["name"] for c in (ans.get("residential") or {}).get("chains") or []}
    fails, warns = check({g["name"]: g for g in d.get("proxy-groups") or []}, G, data, known)
    for w in warns: print("WARN ", w)
    for f in fails: print("FAIL ", f)
    print(f"{'OK' if not fails else 'FAILED'}: {len(fails)} fail, {len(warns)} warn")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
