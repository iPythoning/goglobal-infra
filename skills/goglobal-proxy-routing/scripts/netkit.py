#!/usr/bin/env python3
"""Tiny stdlib HTTP helpers shared by doctor.py / chatgpt_reconnect.py / select_nodes.py / mihomo_core.py.
Cross-platform (macOS, Linux, Windows without bash or curl). Never logs request headers (they may carry a controller secret)."""
import json, socket, ssl, urllib.error, urllib.parse, urllib.request

UA = "Mozilla/5.0 (goglobal-proxy-routing checks)"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def opener(proxy=None, follow=True, direct=False):
    """proxy='http://127.0.0.1:7890' → through the client's mixed port; direct=True → ignore every proxy setting (TUN test)."""
    hs = []
    if proxy:
        hs.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    elif direct:
        hs.append(urllib.request.ProxyHandler({}))
    if not follow:
        hs.append(NoRedirect())
    hs.append(urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    return urllib.request.build_opener(*hs)


def fetch(url, proxy=None, timeout=12, method="GET", headers=None, data=None, follow=True, direct=False, limit=2_000_000):
    """Returns (status, headers_dict, body_text, final_url). status 0 = network error (body = short reason)."""
    h = {"User-Agent": UA, **(headers or {})}
    if data is not None and not isinstance(data, bytes):
        data = json.dumps(data).encode(); h.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with opener(proxy, follow, direct).open(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(limit).decode("utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as e:
        try: body = e.read(limit).decode("utf-8", "replace")
        except Exception: body = ""
        return e.code, dict(e.headers or {}), body, url
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", e)
        return 0, {}, type(e).__name__ + ": " + str(reason)[:160], url


def trace(url="https://www.cloudflare.com/cdn-cgi/trace", **kw):
    """Cloudflare trace → dict (ip, loc, …) or {} on failure."""
    st, _, body, _ = fetch(url, **kw)
    if st != 200: return {}
    return dict(l.split("=", 1) for l in body.splitlines() if "=" in l)


def port_listening(port, host="127.0.0.1", timeout=1.0):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def controller(base, secret=None):
    """mihomo external-controller client: returns call(method, path, body=None) -> (status, json_or_text)."""
    base = base.rstrip("/")
    def call(method, path, body=None):
        hdr = {"Authorization": f"Bearer {secret}"} if secret else {}
        st, _, txt, _ = fetch(base + path, method=method, headers=hdr, data=body, direct=True, timeout=8)
        try: return st, (json.loads(txt) if txt.strip() else None)
        except ValueError: return st, txt
    return call


def q(name):
    return urllib.parse.quote(name, safe="")
