#!/usr/bin/env python3
"""Download the rule-providers of a rendered profile and turn them into plain-text snapshots routing_sim can read.

Why: routing_sim / check_invariants / assign_ai_routes treat RULE-SET lines as opaque unless they get the provider
contents. With a snapshot directory they evaluate the REAL lists (MetaCubeX .mrs via `mihomo convert-ruleset`,
classical yaml/text as-is), so dead rules, shadowing and AI exits are checked against what the client will load.

  ruleset_snapshot.py PROFILE -o DIR [--mihomo BIN] [--proxy http://127.0.0.1:7890] [--only a,b] [--from-dir RAW]
  check_invariants.py PROFILE VALUES --answers A --providers DIR
  assign_ai_routes.py PROFILE ... --providers DIR

Writes DIR/<name>.txt (one entry per line: "+.suffix", "domain", or "TYPE,value") and DIR/manifest.json
(url, behavior, format, sha256 of the downloaded bytes, entry count, fetched_at). No credentials are involved:
provider URLs are public rule lists. --from-dir uses already-downloaded raw files named <name>.<mrs|yaml|list|txt>.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

UA = "clash.meta"


def providers_of(profile_text):
    d = yaml.safe_load(profile_text) or {}
    return {k: v for k, v in (d.get("rule-providers") or {}).items() if isinstance(v, dict)}


def download(url, proxy=None, timeout=40):
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {})]
    op = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with op.open(req, timeout=timeout) as r:
        return r.read()


def classical_lines(raw):
    """yaml payload / plain list -> entry lines (comments dropped)."""
    txt = raw.decode("utf-8", "replace")
    try:
        d = yaml.safe_load(txt)
        if isinstance(d, dict) and isinstance(d.get("payload"), list):
            return [str(x).strip() for x in d["payload"] if str(x).strip()]
    except yaml.YAMLError:
        pass
    out = []
    for line in txt.splitlines():
        s = line.strip().lstrip("-").strip().strip("'\"")
        if s and not s.startswith(("#", "//", "payload")): out.append(s)
    return out


def convert_mrs(binary, behavior, raw):
    with tempfile.TemporaryDirectory() as td:
        src, dst = Path(td, "in.mrs"), Path(td, "out.txt")
        src.write_bytes(raw)
        p = subprocess.run([binary, "convert-ruleset", behavior, "mrs", str(src), str(dst)], capture_output=True, text=True, timeout=120)
        if p.returncode != 0 or not dst.exists():
            raise RuntimeError(f"convert-ruleset failed: {(p.stderr or p.stdout).strip()[:200]}")
        return [l.strip() for l in dst.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]


def snapshot(providers, outdir, binary=None, proxy=None, only=None, from_dir=None, fetch=download, out=print):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    man, errors = {}, []
    for name, spec in providers.items():
        if only and name not in only: continue
        fmt = str(spec.get("format", "yaml")).lower(); beh = str(spec.get("behavior", "classical")).lower()
        url = spec.get("url")
        try:
            raw = None
            if from_dir:
                for ext in (fmt, "mrs", "yaml", "list", "txt"):
                    f = Path(from_dir, f"{name}.{ext}")
                    if f.is_file(): raw = f.read_bytes(); break
            if raw is None:
                if not url: raise RuntimeError("no url (file provider?)")
                raw = fetch(url, proxy=proxy)
            if not raw: raise RuntimeError("empty download")
            if fmt == "mrs":
                if not binary: raise RuntimeError("needs a mihomo binary for convert-ruleset (--mihomo or MIHOMO_BIN)")
                lines = convert_mrs(binary, beh, raw)
            else:
                lines = classical_lines(raw)
            (outdir / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            man[name] = {"url": url, "behavior": beh, "format": fmt, "sha256": hashlib.sha256(raw).hexdigest(),
                         "bytes": len(raw), "entries": len(lines), "fetched_at": int(time.time())}
            out(f"  [OK]  {name}: {len(lines)} entries ({fmt}/{beh})")
            if not lines: errors.append(f"{name}: 0 entries")
        except Exception as e:  # noqa: BLE001 - report every provider, keep going
            errors.append(f"{name}: {e}")
            out(f"  [FAIL] {name}: {e}")
    (outdir / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True), encoding="utf-8")
    return man, errors


def provider_files(snapdir):
    """{provider name: snapshot path} for routing_sim.first_match (only providers listed in the manifest)."""
    if not snapdir: return {}
    d = Path(snapdir); m = d / "manifest.json"
    names = json.loads(m.read_text(encoding="utf-8")).keys() if m.is_file() else [p.stem for p in d.glob("*.txt")]
    return {n: str(d / f"{n}.txt") for n in names if (d / f"{n}.txt").is_file()}


def shadowed(rules, pfiles):
    """Domain rules that can never match because an earlier rule already catches their own domain.
    Returns [(index, rule, earlier_index, earlier_rule, same_target)]."""
    from routing_sim import first_match
    res = []
    for i, r in enumerate(rules):
        p = [x.strip() for x in str(r).split(",")]
        if p[0] not in ("DOMAIN", "DOMAIN-SUFFIX") or len(p) < 3: continue
        m = first_match(rules[:i], p[1], pfiles)
        if m["index"] is not None:
            prev = [x.strip() for x in str(m["rule"]).split(",")]
            # an earlier DOMAIN (exact) does not shadow a SUFFIX rule's subdomains
            if p[0] == "DOMAIN-SUFFIX" and prev[0] == "DOMAIN": continue
            res.append((i, r, m["index"], m["rule"], m["target"] == p[2]))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile"); ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--mihomo"); ap.add_argument("--proxy"); ap.add_argument("--only"); ap.add_argument("--from-dir")
    ap.add_argument("--shadow", action="store_true", help="also list rules shadowed by earlier rules (needs the snapshot)")
    a = ap.parse_args(argv)
    text = Path(a.profile).read_text(encoding="utf-8")
    import validate
    binary = validate.find_mihomo(a.mihomo)
    man, errs = snapshot(providers_of(text), a.out, binary=binary, proxy=a.proxy,
                         only=set(a.only.split(",")) if a.only else None, from_dir=a.from_dir)
    print(f"\n{len(man)} snapshot(s) in {a.out}; {len(errs)} error(s)")
    if a.shadow:
        rules = (yaml.safe_load(text) or {}).get("rules") or []
        for i, r, j, pr, same in shadowed(rules, provider_files(a.out)):
            print(f"  {'redundant' if same else 'DEAD     '} #{i} {r}  <- #{j} {pr}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
