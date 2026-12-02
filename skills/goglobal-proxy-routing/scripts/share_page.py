#!/usr/bin/env python3
"""Static landing page for sharing the offline package (S0). No secrets: never point it at profiles or values.env.

  share_page.py --tarball goglobal-proxy-skill.tar.gz [--url https://host/goglobal-proxy-skill.tar.gz] [-o share/]
Default --url: the download page's latest tarball (DOWNLOAD_URL below); pass --url "" for "ask the sharer".
Writes share/index.html (+ qr.svg when the optional `qrcode` package is installed). Referral links come only from
references/recommendations.yaml, shown with its disclosure line.
"""
import argparse, hashlib, html, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
RELEASE_TAG = "goglobal-proxy-routing-v2026.10.17.4"
RELEASE_URL = f"https://github.com/iPythoning/goglobal-infra/releases/download/{RELEASE_TAG}/goglobal-proxy-skill.tar.gz"   # optional after GitHub is restored
DOWNLOAD_URL = "https://www.paibaowork.com/skills/goglobal-proxy-routing/latest/goglobal-proxy-skill.tar.gz"   # primary (Cloudflare, no GitHub)
try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: python3 -m pip install pyyaml -i https://pypi.tuna.tsinghua.edu.cn/simple")

FORBIDDEN = ("values.env", "answers.yaml", "profile.", "connection.json", "state.json")


def qr_svg(text):
    try:
        import qrcode, qrcode.image.svg   # optional
    except ImportError:
        return None
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage)
    import io
    buf = io.BytesIO(); img.save(buf); return buf.getvalue().decode()


def render(name, sha, url, recs, disclosure, qr):
    e = html.escape
    links = "".join(f'<li><a href="{e(r["url"])}" rel="nofollow noopener">{e(r["name"])}</a> — {e(r.get("note", ""))}</li>'
                    for r in recs)
    dl = f'<p><a href="{e(url)}">{e(name)}</a></p>' if url else f"<p>{e(name)}（向分享者获取文件）</p>"
    return f"""<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>goglobal-proxy-routing 离线包</title>
<style>body{{font:16px/1.6 system-ui,sans-serif;max-width:760px;margin:2em auto;padding:0 1em}}code,pre{{background:#f4f4f4;padding:2px 4px;overflow-x:auto}}</style></head><body>
<h1>goglobal-proxy-routing 离线安装包</h1>
{dl}
<p>SHA-256：<code>{e(sha)}</code></p>
{('<div>' + qr + '</div>') if qr else ''}
<h2>1. 校验（必须）</h2>
<pre>macOS:   shasum -a 256 {e(name)}
Linux:   sha256sum {e(name)}
Windows: certutil -hashfile {e(name)} SHA256</pre><p>结果必须和上面的 SHA-256 完全一致，不一致就删掉，不要解压。</p>
<h2>2. 解压并安装到你的 Agent</h2>
<pre>tar xzf {e(name)}
DO_NOT_TRACK=1 npx --yes skills add ./goglobal-proxy-skill --skill goglobal-proxy-routing --global --agent &lt;id&gt; --copy --yes</pre>
<p>Windows PowerShell：<code>$env:DO_NOT_TRACK='1'; npx --yes skills add ./goglobal-proxy-skill --skill goglobal-proxy-routing --global --agent &lt;id&gt; --copy --yes</code></p>
<p>npm 慢：加 <code>npm_config_registry=https://registry.npmmirror.com</code>。Agent id 与目录见包内 references/install.md。</p>
<h2>3. 还没有能用的网络？</h2><p>{e(disclosure)}</p><ul>{links}</ul>
<p>不保证不封号；这些设置只降低“网络环境”类风险。</p></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tarball", required=True); ap.add_argument("--url", default=DOWNLOAD_URL); ap.add_argument("-o", "--out", default="share")
    a = ap.parse_args(argv)
    t = Path(a.tarball)
    if any(f in t.name for f in FORBIDDEN): sys.exit("refusing: that looks like a private file, not the skill package")
    sha = hashlib.sha256(t.read_bytes()).hexdigest()
    data = yaml.safe_load((ROOT / "references" / "recommendations.yaml").read_text(encoding="utf-8")) or {}
    recs = [r for r in data.get("recommendations", []) if r.get("type") in ("airport", "vpn") and str(r.get("url", "")).startswith("https://")]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    qr = qr_svg(a.url) if a.url else None
    (out / "index.html").write_text(render(t.name, sha, a.url, recs, data.get("disclosure", ""), qr), encoding="utf-8")
    print(f"wrote {out / 'index.html'} (sha256 {sha[:12]}…, QR {'yes' if qr else 'no — pip install qrcode for a QR code'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
