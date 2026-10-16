#!/usr/bin/env python3
"""Pinned mihomo TEST core (for `mihomo -t` only — never replaces the client's own core).

  mihomo_core.py path                 # print the cached core path (exit 1 if none)
  mihomo_core.py fetch [--no-mirror]  # download the pinned build for this OS/CPU, verify SHA-256, cache it
  mihomo_core.py verify FILE          # check a file you downloaded yourself against the pinned SHA-256

Download order: GitHub release → third-party GitHub accelerators (community-run, NOT affiliated with GitHub or
MetaCubeX; they could serve anything, which is why the SHA-256 below is checked BEFORE the file is unpacked or run).
Override with GGPR_GH_MIRRORS="https://mirror.example/,..." (prefix + original URL) or --no-mirror.
Pinned digests were read from the GitHub release API (asset `digest`) and re-computed by download on 2026-10-16.
"""
import argparse, gzip, hashlib, io, os, platform, shutil, stat, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netkit  # noqa: E402

VERSION = "v1.19.32"   # built with go1.26.8 → supports Reality X25519MLKEM768
BASE = f"https://github.com/MetaCubeX/mihomo/releases/download/{VERSION}/"
ASSETS = {  # (os, arch) -> (asset, sha256)
    ("darwin", "arm64"): ("mihomo-darwin-arm64-v1.19.32.gz", "3312a6780652c622890fd4357c6a853bbf865464fd047ac7b7f52dab8de18652"),
    ("darwin", "amd64"): ("mihomo-darwin-amd64-compatible-v1.19.32.gz", "18b382df77bded2ad0fb3db27db5636cb15b20729d5ba995a357eeb9b46bf507"),
    ("linux", "amd64"): ("mihomo-linux-amd64-compatible-v1.19.32.gz", "ba3ce607747a07f948fc35780e108a4a7c7f552a38b9bd4d115f313ebcb89c20"),
    ("linux", "arm64"): ("mihomo-linux-arm64-v1.19.32.gz", "9dd862e28b46ff7d775f169cceebc28deccaa0a9e804237d421cd2571e0caba0"),
    ("windows", "amd64"): ("mihomo-windows-amd64-compatible-v1.19.32.zip", "974a4d7ad69aed27aa2e8f91d61113573c14dadb14562c63e58effabf59816f0"),
    ("windows", "arm64"): ("mihomo-windows-arm64-v1.19.32.zip", "7a4f6e58af9a120920935f2150cf642d945085fdb3e753314505b334234e1d1e"),
}
DEFAULT_MIRRORS = ["", "https://ghfast.top/", "https://gh-proxy.com/", "https://ghproxy.net/"]   # "" = GitHub itself


def target():
    o = {"darwin": "darwin", "linux": "linux", "win32": "windows"}.get(sys.platform)
    m = platform.machine().lower()
    a = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(m)
    if not o or not a: raise SystemExit(f"no pinned mihomo build for {sys.platform}/{m} — pass --mihomo <core> instead")
    return o, a


def cache_path():
    import private
    exe = ".exe" if sys.platform == "win32" else ""
    return private.config_dir() / "bin" / f"mihomo-{VERSION}{exe}"


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def mirrors(no_mirror=False):
    if no_mirror: return [""]
    env = os.environ.get("GGPR_GH_MIRRORS")
    return [""] + [m.strip() for m in env.split(",") if m.strip()] if env else DEFAULT_MIRRORS


def download(asset, digest, mirror_list, fetch=netkit.fetch, out=print):
    """Try each source; return the verified archive bytes. A wrong checksum is never accepted (tries the next source)."""
    url = BASE + asset
    for m in mirror_list:
        src = (m + url) if m else url
        label = "GitHub" if not m else f"third-party mirror {m}"
        try:
            st, b = fetch_bytes(src, fetch)
        except Exception as e:   # noqa: BLE001 — any transport problem → next source
            out(f"  {label}: {type(e).__name__}"); continue
        if st != 200 or not b:
            out(f"  {label}: HTTP {st}"); continue
        got = sha256(b)
        if got != digest:
            out(f"  {label}: SHA-256 MISMATCH (got {got[:12]}…, want {digest[:12]}…) — rejected"); continue
        out(f"  {label}: OK, SHA-256 verified")
        return b
    raise SystemExit("could not obtain a verified mihomo test core (all sources failed). Download "
                     f"{asset} manually, then: mihomo_core.py verify <file>")


def fetch_bytes(url, fetch):
    if fetch is not netkit.fetch:
        return fetch(url)
    import urllib.error, urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": netkit.UA})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read(80_000_000)
    except urllib.error.HTTPError as e:
        return e.code, b""


def unpack(asset, blob):
    if asset.endswith(".gz"):
        return gzip.decompress(blob)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".exe")]
        if len(names) != 1: raise SystemExit("unexpected zip layout")
        return z.read(names[0])


def install(binary, dest):
    import private
    private.ensure_dir(dest.parent)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(binary)
    tmp.chmod(tmp.stat().st_mode | stat.S_IXUSR)
    os.replace(tmp, dest)
    return dest


def version_line(binary):
    try:
        r = subprocess.run([str(binary), "-v"], capture_output=True, text=True, timeout=20)
        return (r.stdout or r.stderr).splitlines()[0] if (r.stdout or r.stderr) else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def fetch_core(no_mirror=False, fetch=netkit.fetch, out=print, dest=None, assets=ASSETS, tgt=None):
    asset, digest = assets[tgt or target()]
    out(f"mihomo test core {VERSION} ({asset})")
    blob = download(asset, digest, mirrors(no_mirror), fetch=fetch, out=out)
    dest = install(unpack(asset, blob), Path(dest) if dest else cache_path())
    out(f"cached: {dest}")
    return dest


def cached():
    p = cache_path()
    return p if p.is_file() and os.access(p, os.X_OK) else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("path")
    f = sp.add_parser("fetch"); f.add_argument("--no-mirror", action="store_true")
    v = sp.add_parser("verify"); v.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd == "path":
        p = cached(); print(p or "no cached core (run: mihomo_core.py fetch)"); return 0 if p else 1
    if a.cmd == "fetch":
        p = fetch_core(a.no_mirror); print(version_line(p)); return 0
    asset, digest = ASSETS[target()]
    blob = Path(a.file).read_bytes()
    if sha256(blob) != digest:
        print(f"MISMATCH: {a.file} is not {asset}"); return 1
    p = install(unpack(asset, blob), cache_path()); print(f"verified and cached: {p}"); return 0


if __name__ == "__main__":
    sys.exit(main())
