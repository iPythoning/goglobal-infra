# Optional: edgetunnel on a Cloudflare Worker (free edge line → residential exit)

[cmliu/edgetunnel](https://github.com/cmliu/edgetunnel) runs VLESS/Trojan over WS-TLS on a Worker. With `SOCKS5`/`GO2SOCKS5` (or KV `config.json` → SOCKS5, global mode) the Worker connects onward to your residential SOCKS5, so the exit is still the residential IP.

**Warnings**
- Using Workers as a general proxy violates Cloudflare's terms. Use a **separate, throw-away account and domain** — never the account/zone that hosts business sites.
- SOCKS5 credentials end up in Worker config/KV and may appear in the WS path of subscription links. Treat links as secrets; rotate on leak.
- Free plan: 100k requests/day. `*.workers.dev` is DNS-poisoned/blocked in mainland China.

**Deploy outline**
1. New Worker from the repo source; disable `workers.dev`; bind a KV namespace as `KV`; secrets `ADMIN`, `UUID`, `KEY`.
2. Custom domain `${EDGE_SUBDOMAIN}.${YOUR_THROWAWAY_DOMAIN}`. If a wildcard route (`*domain/*`) to another Worker exists, add a specific route for the subdomain.
3. Set SOCKS5 → `${RESIDENTIAL_SOCKS5_USER}:${RESIDENTIAL_SOCKS5_PASS}@${RESIDENTIAL_SOCKS5_HOST}:${RESIDENTIAL_SOCKS5_PORT}` (global).
4. Client node: server = a **preferred Cloudflare IP** (test several; quality varies a lot, some return 403 or crawl), `servername`/`Host` = the custom domain, port 443/2053/2083/2087/2096/8443.
5. Verify exit = residential IP (`/cdn-cgi/trace` via that node) and compare latency/throughput with your HK relay and US VPS chain. In one test: latency ≈ HK relay, non-CF throughput ≈ 1 MB/s, slower than a VPS chain.
6. Add it only as an extra option inside the residential group (`🏠 美国住宅`) (it exits at the residential IP), list it in `RESIDENTIAL_RELAY_NODES`, and rerun `check_invariants.py`.

**Remove**: delete the route, custom domain (removes its DNS record), Worker, KV namespace.
