#!/usr/bin/env python3
"""Render profile.template.yaml with a private values.env.

Usage: python3 render_profile.py TEMPLATE VALUES_ENV -o OUTPUT
- ${NAME} and ${NAME:-default} are replaced; any unresolved placeholder aborts.
- Values that need YAML quoting are emitted JSON-quoted (unless the placeholder is already inside quotes).
- No network access; never prints secret values.
"""
import argparse, json, os, re, sys

PH = re.compile(r"\$\{([A-Z0-9_]+)(?::-([^}]*))?\}")
SAFE = re.compile(r"^[A-Za-z0-9._~/:@+=\-]*$")

def load_env(path):
    vals = {}
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        vals[k.strip()] = v
    return vals

def render(text, vals):
    missing = set()
    out_lines = []
    for line in text.splitlines(keepends=True):
        def sub(m):
            name, default = m.group(1), m.group(2)
            v = vals.get(name, os.environ.get(name))
            if v in (None, ""):
                if default is None:
                    missing.add(name); return m.group(0)
                v = default
            before = line[: m.start()]
            in_quotes = before.count("'") % 2 == 1 or before.count('"') % 2 == 1
            in_comment = "#" in before and not in_quotes and before.lstrip().startswith("#")
            if in_quotes or in_comment or SAFE.match(v):
                return v
            return json.dumps(v, ensure_ascii=False)
        out_lines.append(PH.sub(sub, line))
    return "".join(out_lines), missing

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template"); ap.add_argument("values"); ap.add_argument("-o", "--output", required=True)
    a = ap.parse_args()
    text, missing = render(open(a.template, encoding="utf-8").read(), load_env(a.values))
    if missing:
        print("ERROR: unresolved placeholders: " + ", ".join(sorted(missing)), file=sys.stderr); sys.exit(2)
    if os.path.exists(a.output):
        print(f"ERROR: {a.output} exists; choose a new name (never overwrite a live profile here)", file=sys.stderr); sys.exit(3)
    fd = os.open(a.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"rendered -> {a.output} (mode 600). Next: check_invariants.py and mihomo -t")

if __name__ == "__main__":
    main()
