"""Tiny first-match rule simulator for mihomo profiles (domain rules only, TCP/443).

Used by assign_ai_routes.py and check_invariants.py. No network.
- DOMAIN / DOMAIN-SUFFIX / DOMAIN-KEYWORD / DOMAIN-REGEX / MATCH are evaluated.
- RULE-SET: evaluated if a local classical/domain text|yaml file is supplied (provider_files[name]; build the files
  with scripts/ruleset_snapshot.py, which downloads the providers and converts .mrs via `mihomo convert-ruleset`);
  otherwise it is *opaque*: recorded in `opaque_before` and skipped (it might match earlier in reality).
- GEOSITE: opaque. IP rules: skipped (domain flows; with fake-ip most never resolve locally).
- AND/OR/NOT: skipped (UDP-only QUIC rules etc.).
"""
import re

AUTO_TYPES = {"url-test", "fallback", "load-balance"}

def load_ruleset_file(path):
    doms = []
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh: txt = fh.read()
    except OSError:
        return None
    for line in txt.splitlines():
        s = line.strip().lstrip("-").strip().strip("'\"")
        if not s or s.startswith("#") or s.startswith("payload"):
            continue
        if "," in s:
            t, v = s.split(",", 1)
            doms.append((t.strip().upper(), v.split(",")[0].strip()))
        elif s.startswith("+."):
            doms.append(("DOMAIN-SUFFIX", s[2:]))
        else:
            doms.append(("DOMAIN", s))
    return doms

def _match(kind, val, host):
    host = host.lower(); val = val.lower()
    if kind == "DOMAIN": return host == val
    if kind == "DOMAIN-SUFFIX": return host == val or host.endswith("." + val)
    if kind == "DOMAIN-KEYWORD": return val in host
    if kind == "DOMAIN-REGEX":
        try: return re.search(val, host) is not None
        except re.error: return False
    return False

def first_match(rules, host, provider_files=None):
    provider_files = provider_files or {}
    cache = {}
    opaque = []
    for i, r in enumerate(rules):
        parts = [p.strip() for p in str(r).split(",")]
        t = parts[0].upper()
        if t == "MATCH":
            return {"index": i, "rule": r, "target": parts[1], "opaque_before": opaque}
        if t in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-REGEX") and len(parts) >= 3:
            if _match(t, parts[1], host):
                return {"index": i, "rule": r, "target": parts[2], "opaque_before": opaque}
        elif t == "RULE-SET" and len(parts) >= 3:
            name = parts[1]
            if name in provider_files:
                if name not in cache: cache[name] = load_ruleset_file(provider_files[name])
                entries = cache[name]
                if entries is None: opaque.append(name); continue
                if any(_match(k, v, host) for k, v in entries):
                    return {"index": i, "rule": r, "target": parts[2], "opaque_before": opaque}
            else:
                opaque.append(name)
        elif t == "GEOSITE":
            opaque.append("geosite:" + parts[1])
    return {"index": None, "rule": None, "target": None, "opaque_before": opaque}

def resolve(groups, proxies, name, path=()):
    """Return list of leaf descriptors reachable from `name`.
    Each leaf: (kind, name, via) with kind in NODE/DIRECT/REJECT/AUTO/PROVIDER/MISSING."""
    out = []
    if name in ("DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"):
        return [(name if name != "REJECT-DROP" else "REJECT", name, path)]
    if name in path:
        return out
    g = groups.get(name)
    if g is None:
        return [("NODE", name, path)] if name in proxies else [("MISSING", name, path)]
    if g.get("type") in AUTO_TYPES:
        out.append(("AUTO", name, path))
    if g.get("use") or g.get("include-all") or g.get("include-all-proxies"):
        out.append(("PROVIDER", name, path))
    for m in g.get("proxies", []) or []:
        out.extend(resolve(groups, proxies, m, path + (name,)))
    return out

def probes_for(service):
    if service.get("probe"):
        return list(service["probe"])
    return list(service.get("domain", [])) + list(service.get("domain_suffix", []))
