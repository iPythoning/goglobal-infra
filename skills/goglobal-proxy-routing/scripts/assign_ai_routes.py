#!/usr/bin/env python3
"""Generate a deterministic AI routing block for ANY mihomo profile from references/ai-services.yaml.

What it does (text-level edit, comments elsewhere preserved, idempotent via managed markers):
 1. Adds/refreshes an explicit AI group (select) whose options are only the members you pass with
    --ai-members (each must resolve to non-auto, non-provider, non-DIRECT leaves — e.g. your residential group).
 2. Inserts a managed rules block right after the anchor rule (default: the last of LinkedIn/QUIC/openai/claude
    hard rules at the top): QUIC rejects + every catalog domain -> AI group (or dedicated group) + catch-all rule-set.
 3. Optionally makes another select group (e.g. the Google group) default to the AI group (--default-to-ai GROUP).
 4. Strips auto/url-test/fallback/provider options from the AI group and from --sanitize groups.
 5. Prints a per-domain resolution report (rule hit, target, leaves) and fails if any AI probe can reach AUTO/PROVIDER/DIRECT.

Usage:
  assign_ai_routes.py PROFILE [--answers answers.yaml] --ai-members '<residential line 1>,<line 2>' \
      [--dedicated openai='<ChatGPT group>'] [--ai-group '<group>'] [--default-to-ai '<Google group>'] \
      [--anchor-regex '^- RULE-SET,claude,'] [--sanitize '<group>'] [--providers SNAPDIR] -o NEW_PROFILE   (report only: omit -o)
"""
import argparse, os, re, sys
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from routing_sim import first_match, resolve, probes_for

BEGIN_R = "# >>> ai-routes (managed by assign_ai_routes.py; edit references/ai-services.yaml instead) >>>"
END_R = "# <<< ai-routes <<<"
BEGIN_G = "# >>> ai-group (managed by assign_ai_routes.py) >>>"
END_G = "# <<< ai-group <<<"

def strip_block(text, b, e):
    return re.sub(re.escape(b) + r".*?" + re.escape(e) + r"\n?", "", text, flags=re.S)

def build_rules(cat, ai_group, dedicated, existing_rules):
    lines, seen = [BEGIN_R], set(existing_rules)
    def add(r):
        if r not in seen: lines.append(r); seen.add(r)
    for s in cat["services"]:
        if s.get("quic_block"):
            for d in s.get("domain_suffix", []) + s.get("domain", []):
                add(f"- AND,((NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,{d})),REJECT")
    for s in cat["services"]:
        ex = s["exit"]
        if ex == "residential": tgt = ai_group
        elif ex.startswith("dedicated:"):
            key = ex.split(":", 1)[1]
            if key not in dedicated: sys.exit(f"service {s['id']} needs --dedicated {key}=<group>")
            tgt = dedicated[key]
        else: sys.exit(f"unknown exit {ex} for {s['id']}")
        lines.append(f"# {s['id']}: {s.get('name','')}")
        for d in s.get("domain", []): add(f"- DOMAIN,{d},{tgt}")
        for d in s.get("domain_suffix", []): add(f"- DOMAIN-SUFFIX,{d},{tgt}")
        for k in s.get("domain_keyword", []): add(f"- DOMAIN-KEYWORD,{k},{tgt}")
        for rs in s.get("rule_set", []): add(f"- RULE-SET,{rs},{tgt}")
    lines.append(END_R)
    return "\n".join(lines) + "\n"

def report(d, cat, ai_group, dedicated, provider_files=None):
    groups = {g["name"]: g for g in d.get("proxy-groups", [])}
    proxies = {p["name"]: p for p in d.get("proxies", [])}
    rules = [r for r in d.get("rules", [])]
    bad = []
    rows = []
    for s in cat["services"]:
        if s.get("rule_set") and not probes_for(s): continue
        allowed = ai_group if s["exit"] == "residential" else dedicated.get(s["exit"].split(":", 1)[1])
        for h in probes_for(s):
            m = first_match(rules, h, provider_files)
            leaves = resolve(groups, proxies, m["target"]) if m["target"] else [("MISSING", "no rule", ())]
            kinds = {k for k, _, _ in leaves}
            status = "OK"
            if m["target"] != allowed:
                status = "WRONG-GROUP"
            if kinds & {"AUTO", "PROVIDER", "DIRECT", "MISSING"}:
                status = "BACKUP-AUTO" if (s.get("allow_backup") and m["target"] == allowed and "DIRECT" not in kinds) else "AUTO/DIRECT"
            rows.append((s["id"], h, m["index"], m["target"], status, sorted({n for k, n, _ in leaves if k in ("NODE", "AUTO", "PROVIDER", "DIRECT")})[:4]))
            if status not in ("OK", "BACKUP-AUTO"): bad.append((h, status, m["target"]))
    return rows, bad

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile"); ap.add_argument("--catalog", default=os.path.join(os.path.dirname(__file__), "..", "references", "ai-services.yaml"))
    ap.add_argument("--answers", help="answers.yaml with group_names (default: templates/answers.example.yaml)")
    ap.add_argument("--ai-group", help="default: group_names.residential from answers"); ap.add_argument("--ai-members", required=True, help="comma-separated")
    ap.add_argument("--dedicated", action="append", default=[], help="key=group (default: openai=group_names.chatgpt)")
    ap.add_argument("--default-to-ai", action="append", default=[], help="select group that should default to the AI group")
    ap.add_argument("--sanitize", action="append", default=[], help="extra groups to strip auto/provider options from")
    ap.add_argument("--anchor-regex", default=r"^- RULE-SET,claude,")
    ap.add_argument("--providers", help="rule-set snapshot dir from scripts/ruleset_snapshot.py (evaluate RULE-SETs for real)")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    import names as N
    G = N.load(a.answers)["group_names"]
    a.ai_group = a.ai_group or G.get("residential")
    if not a.dedicated and G.get("chatgpt"): a.dedicated = [f"openai={G['chatgpt']}"]
    cat = yaml.safe_load(open(a.catalog, encoding="utf-8"))
    dedicated = dict(x.split("=", 1) for x in a.dedicated)
    members = [m.strip() for m in a.ai_members.split(",") if m.strip()]
    text = open(a.profile, encoding="utf-8").read()
    text = strip_block(strip_block(text, BEGIN_R, END_R), BEGIN_G, END_G)
    d0 = yaml.safe_load(text)
    groups = {g["name"]: g for g in d0.get("proxy-groups", [])}
    proxies = {p["name"]: p for p in d0.get("proxies", [])}
    if a.ai_group in groups: sys.exit(f"group '{a.ai_group}' already exists outside the managed ai-group markers; wrap it in the markers or pass another --ai-group")
    # validate members
    for m in members:
        kinds = {k for k, _, _ in resolve(groups, proxies, m)}
        if kinds & {"AUTO", "PROVIDER", "DIRECT", "MISSING"}:
            sys.exit(f"--ai-members '{m}' can reach {sorted(kinds & {'AUTO','PROVIDER','DIRECT','MISSING'})}; pass only explicit non-auto lines (run with --sanitize on it first or choose another)")
    lines = text.split("\n")
    # sanitize groups (text-level: remove '  - <member>' lines inside the named group's proxies list)
    for gname in a.sanitize:
        g = groups.get(gname)
        if not g: sys.exit(f"--sanitize group '{gname}' not found")
        if g.get("use"): sys.exit(f"group '{gname}' uses providers; convert it to an explicit list manually")
        drop = [m for m in g.get("proxies", []) if {k for k, _, _ in resolve(groups, proxies, m)} & {"AUTO", "PROVIDER", "DIRECT"}]
        if drop and len(drop) == len(g.get("proxies", [])): sys.exit(f"sanitizing '{gname}' would empty it")
        if drop:
            out, inside = [], False
            for l in lines:
                if l.startswith("- name: "): inside = (l[8:].strip().strip("'\"") == gname)
                if inside and l.strip().startswith("- ") and l.strip()[2:].strip().strip("'\"") in drop and l.startswith("  "):
                    print(f"sanitize: removed '{l.strip()[2:]}' from {gname}"); continue
                out.append(l)
            lines = out
    # default-to-ai: insert AI group as first option of the given select groups
    for gname in a.default_to_ai:
        g = groups.get(gname)
        if not g or g.get("type") != "select" or "proxies" not in g: sys.exit(f"--default-to-ai '{gname}' must be an existing select group with proxies")
        for i, l in enumerate(lines):
            if l == f"- name: {gname}":
                j = i + 1
                while j < len(lines) and lines[j].strip() != "proxies:": j += 1
                if j < len(lines) and lines[j + 1].strip() != f"- {a.ai_group}":
                    lines.insert(j + 1, f"  - {a.ai_group}")
                break
    text = "\n".join(lines)
    # group block at top of proxy-groups
    gblock = BEGIN_G + "\n# Every AI/LLM service and its dependent domains -> this group. Explicit lines only; never url-test/fallback/airport auto.\n" \
             + f"- name: {a.ai_group}\n  type: select\n  proxies:\n" + "".join(f"  - {m}\n" for m in members) + END_G + "\n"
    if "\nproxy-groups:\n" not in text: sys.exit("no top-level proxy-groups: section")
    text = text.replace("\nproxy-groups:\n", "\nproxy-groups:\n" + gblock, 1)
    # rules block after anchor (last match of anchor regex inside rules)
    lines = text.split("\n")
    try:
        r0 = lines.index("rules:")
    except ValueError:
        sys.exit("no top-level rules: section")
    anchor = None
    for i in range(r0 + 1, len(lines)):
        if lines[i] and not lines[i].startswith(("-", "#", " ")): break
        if re.search(a.anchor_regex, lines[i]): anchor = i
    if anchor is None: sys.exit(f"anchor rule /{a.anchor_regex}/ not found in rules")
    rblock = build_rules(cat, a.ai_group, dedicated, [l.strip() for l in lines[r0 + 1:]]).rstrip("\n")
    lines.insert(anchor + 1, rblock)
    text = "\n".join(lines)
    # rule providers
    d = yaml.safe_load(text)
    rp = d.get("rule-providers") or {}
    for name, spec in (cat.get("rule_providers") or {}).items():
        if name not in rp:
            blk = f"  {name}:\n" + "".join(f"    {k}: {v}\n" for k, v in spec.items())
            if "\nrule-providers:\n" in text: text = text.replace("\nrule-providers:\n", "\nrule-providers:\n" + blk, 1)
            else: text = text.rstrip("\n") + "\nrule-providers:\n" + blk
    d = yaml.safe_load(text)
    from ruleset_snapshot import provider_files
    rows, bad = report(d, cat, a.ai_group, dedicated, provider_files(a.providers))
    print(f"{'service':<20} {'probe host':<44} {'rule#':>5}  {'target':<14} status")
    for sid, h, idx, tgt, st, lv in rows:
        print(f"{sid:<20} {h:<44} {str(idx):>5}  {str(tgt):<14} {st}  {', '.join(lv)}")
    if bad:
        print(f"\nFAILED: {len(bad)} AI hosts not deterministic: " + "; ".join(f"{h}->{t} ({s})" for h, s, t in bad[:10]))
    if a.output:
        if os.path.exists(a.output): sys.exit(f"{a.output} exists; refusing to overwrite")
        if bad: sys.exit("not writing output because of failures")
        fd = os.open(a.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(text)
        print(f"\nwrote {a.output}")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
