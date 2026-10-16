# Planned: Worker-hosted master profile (online update)

Goal: edit one master profile in the cloud; every client (FlClash, Verge, phones) auto-updates.

Design
- A Cloudflare Worker serves `GET /sub/<long-random-token>` → the rendered profile from KV (`profile:current`), `Content-Type: text/yaml`, `Cache-Control: no-store`. Different tokens per device so one can be revoked.
- Airport subscriptions stay as `proxy-providers` URLs **inside** the profile (clients fetch airports directly), or the Worker proxies them with its own cache — the first is simpler and keeps airport traffic off the Worker. Either way the airport URLs and self-built node secrets live only in KV/Worker secrets, never in a repo.
- Versioning: `profile:vN` keys + `profile:current` pointer; rollback = move the pointer. Keep the last N.
- Publish flow: render locally → `check_invariants.py` → `mihomo -t` → upload to KV → bump version. Never publish a profile that fails the invariants.
- Optional `?client=flclash|verge` to toggle client-specific fields; optional `subscription-userinfo` header.
- Client: FlClash/Verge add a Remote profile with that URL, auto-update every 6–24 h. Note FlClash still needs the profile re-selected to apply some changes.
- Security: token in path + optional Basic auth, no logging of query/path, rate-limit, separate Worker from business zones. This Worker only serves config (no proxying).
- SaaS path later: per-user tokens → per-user KV profile, a pool of static residential IPs and relay VPSs assigned per user; the invariant checker becomes a server-side gate.
