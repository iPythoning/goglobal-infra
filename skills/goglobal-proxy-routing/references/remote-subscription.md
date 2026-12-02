# Remote subscription: cfg-hub Worker (online-editable master profile)

Implemented in [`worker/`](../worker/README.md). One Cloudflare Worker serves the profile this skill builds as a remote
subscription; every client (FlClash, Clash Verge, mihomo on phones) auto-updates from it, and you edit it online.

- **Same output as the skill.** The Worker runs a JS port of `build_profile.py` over the skill's modules, AI catalog and
  base settings (regenerate `worker/src/bundle.js` with `worker/build.sh` whenever the skill changes). `test_parity.mjs` checks
  byte-identical output for the same answers + values.
- **Same gate.** Every save, rollback and render runs the invariants (AI/Claude/LinkedIn/payments only to the residential
  group, whose members all land on the one residential IP; no url-test/fallback/DIRECT/airport there; DNS via the residential
  group; TikTok cannot reach HK; Stripe/PayPal before the OpenAI set). A failing config is never saved or served.
- **Data.** answers (modules, group names, exits, pools, nodes, airports, custom_rules, `subscription:` options) in KV; secrets
  (airport URLs, node UUIDs/keys/passwords) AES-GCM encrypted in KV with a Worker secret; tokens stored only as hashes.
  Last 20 versions kept, one-click rollback.
- **Airports stay `proxy-providers` URLs** inside the profile, so clients fetch them directly; the Worker fetches only the
  airport named in `subscription.userinfo_from`, for the `subscription-userinfo` header (cached).
- **URLs.** `GET /sub/<long random token>` (YAML, `profile-update-interval`, filename, userinfo) · `/admin/<separate token>` page
  + password · `/admin/<token>/api/*` JSON API with a bearer token for agents. Everything else is a plain 404.
- **Hosting rules.** Separate neutral Worker on a neutral subdomain of a zone you own, as a custom domain (`*.workers.dev`
  is blocked in mainland China). If the zone has a wildcard route, add a specific `host/*` route to this Worker. Do not put it
  on business domains or next to unrelated Workers. This Worker serves config only; it proxies no traffic.
- **Client switch.** FlClash: 配置 → 添加 → URL, auto-update 6 h. After switching, reselect manual choices (residential chain in
  the residential group, your VPS in the ChatGPT group). Keep the previous local profile as a fallback.
- **QR for phones (checked 2026-10-17).** The admin HTML page does **not** render a subscription QR; copy the `/sub/<long-random-token>` URL.
  `deploy.py run … --qr` prints a terminal QR of `SUB_URL`. Shadowrocket can scan a QR that encodes that full HTTPS URL, or paste the URL.
  Do not paste the token URL into third-party online QR websites. Multi-platform import steps: [clients/](clients/README.md).
- **SaaS path.** All keys are `t:<tenant>:…` and tokens map to a tenant, so more users = `make_tenant.mjs` + their own answers;
  per-user residential IPs / relays are just per-tenant nodes; the invariant gate stays server-side.

## Deploy with deploy.py (agent-run; the human logs in)

1. **Human, once:** run `npx wrangler login` (browser Cloudflare OAuth). The agent never sees a token.
2. **Agent:** pick a subdomain of a **neutral, non-business** domain in that account. Put business domains in the private deny list:
   - `~/.config/goglobal-proxy/cfg-hub/deny-domains.txt`, or
   - `GGPR_DENY_DOMAINS`.
   ```sh
   python3 worker/deploy.py plan --host cfg.example.net            # touches nothing; show it to the user
   python3 worker/deploy.py run  --host cfg.example.net --confirm [--qr]   # only after an explicit yes
   ```
3. `run` does the following:
   - checks `wrangler whoami`;
   - refuses a denied or business domain, `*.workers.dev` and apex hosts;
   - refuses an existing Worker of that name it didn't create (`--update-existing` overrides);
   - builds, then creates or reuses the KV namespace;
   - writes `wrangler.toml` privately and deploys with a custom domain;
   - generates `ENC_KEY` / `SESSION_KEY` and sends them through stdin, never printed;
   - creates the tenant tokens and a PBKDF2 admin password, and seeds the KV;
   - PUTs answers + values (`init.json`);
   - prints the subscription and admin URLs (plus an optional QR).
4. **Private files:** `~/.config/goglobal-proxy/cfg-hub/<name>/`, holding the credentials, worker-secrets.env, wrangler.toml and deploy.json.
5. **Verify:** download `/sub` once and run `validate.py` on it.

Offline tests use a mock wrangler runner and a fake API (`scripts/tests/test_p2.py::Deploy`).
