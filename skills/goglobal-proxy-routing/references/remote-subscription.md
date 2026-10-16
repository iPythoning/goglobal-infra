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
- **SaaS path.** All keys are `t:<tenant>:…` and tokens map to a tenant, so more users = `make_tenant.mjs` + their own answers;
  per-user residential IPs / relays are just per-tenant nodes; the invariant gate stays server-side.
