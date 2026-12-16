# Troubleshooting checklist / 逐项排查

Run `python3 scripts/doctor.py --profile <profile>` first (Windows/macOS/Linux; `doctor.sh` is a wrapper; env `PROXY`, `MIHOMO_BIN`, `CHATGPT_EXPECTED_IP`, `RESIDENTIAL_EXIT_IP`). Then go item by item. `${PROXY}` = client mixed port, e.g. `http://127.0.0.1:7890`.

| # | symptom | check | fix |
|---|---|---|---|
| 1 | Profile change has no effect | Is the edited file the **current** profile? FlClash: `plutil -p ~/Library/Preferences/com.follow.clash.plist \| grep currentProfileId` | Edit `<currentProfileId>.yaml`; then re-select the profile / reopen FlClash (no external reload). |
| 2 | Reality nodes all time out after server upgrade | `<core> -v` shows `go1.22`? | Xray ≥ 26.9.8 + `support-x25519mlkem768: true` needs a go1.26 mihomo. Clash Verge Rev: replace app core **and** service core (see clients.md). |
| 3 | Config rejected | `python3 scripts/validate.py profile.yaml values.env [<mihomo>] [answers.yaml] --fetch-core` | Fix the reported line; never test inside the live client dir. |
| 4 | Claude/LinkedIn/payments not on residential IP | `python3 scripts/check_invariants.py profile.yaml values.env`; live (consented): `curl -s -x ${PROXY} https://ipinfo.io/ip` (ipinfo is routed to the residential group) | Remove any option not exiting at the residential IP; reselect it in `🏠 美国住宅` (or your `group_names.residential`). |
| 5 | LinkedIn opens linkedin.cn | `curl -s -o /dev/null -w '%{redirect_url}\n' -x ${PROXY} https://www.linkedin.com/` | LinkedIn rules must be first and point to `🏠 美国住宅`; clear linkedin cookies. |
| 6 | DNS leak | `grep -n fallback profile.yaml` (must be empty); ipleak/dnsleaktest show only foreign resolvers | Use the DNS block in architecture.md; browser Secure DNS off or set to the same; `ipv6: false`. |
| 7 | ChatGPT "reconnecting…" loops | `python3 scripts/chatgpt_reconnect.py` | QUIC reject rules; OpenAI group on the fixed VPS; since v2026.10.17.4 the profile sets `keep-alive-idle: 60` / `keep-alive-interval: 30` and `🤖 ChatGPT` is a fallback group (own node → airport backup) — refresh the subscription, and on your own VPS set xray `policy.levels.0.connIdle` ≥ 1800; comment out dead local bridge `base_url` in `~/.codex/config.toml` (`--fix`); `--restart-app`. |
| 8 | ChatGPT says unsupported region | `curl -s -x ${PROXY} https://chatgpt.com/cdn-cgi/trace \| grep -E 'ip=\|loc='` | `loc` must not be HK/CN; backup group must exclude 香港. |
| 9 | TikTok shows "discontinued in Hong Kong" or wrong country | `curl -sL -x ${PROXY} https://www.tiktok.com/explore \| grep -o '"region":"[A-Z]*"'` | TikTok group must not reach HK; re-probe nodes (some IPs geolocate to BR/AE). |
| 10 | Netflix proxy error / wrong catalog | `curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' -x ${PROXY} https://www.netflix.com/title/70143836` | Pick a region that returns 301 to `/xx/` (or 200 = US). |
| 11 | Claude Code `ECONNREFUSED 127.0.0.1:<port>` | `echo $ANTHROPIC_BASE_URL`; `doctor.py` section I | You opted into a local gateway and it is not running: start it (Login Items), **or** go back to the default: `unset ANTHROPIC_BASE_URL` and use TUN (see #15). |
| 12 | Subscriptions not updating | provider `interval`, `proxy:` field; `curl -sI <sub url>` from the same network | Airport URL blocked → let the provider download via a proxy group (`proxy:`). |
| 13 | Rule sets missing | client log "rule provider … failed"; `doctor.py --controller http://127.0.0.1:9090` lists providers with 0 rules | raw.githubusercontent.com blocked on first load: retry with system proxy on, or switch to a jsDelivr mirror URL. Until a list loads, its RULE-SET matches nothing (AI domains fall through to later explicit lines). cfg-hub users: `doctor.py --rp-mirror https://<host>/rp/` checks the `/rp/` mirror. |
| 14 | Everything slow at night | `node_probe.py` latency; `·稳定` group shows which entry | url-test retests every 300 s; switch the platform group to another region if one zone is down. |
| 15 | System traffic bypasses the proxy / Claude Code flagged | `doctor.py` sections A + B2 (System Proxy state, proxy env vars, direct-path exit) | **TUN ON + System Proxy OFF**, then remove proxy env vars and base-URL relays from your shell profile. Do **not** export `HTTPS_PROXY` for Claude Code. See §15 below. |
| 16 | IP checker shows datacenter for "residential" airport node | ipinfo org / ASN | An airport label "住宅" is not proof; keep Claude on your own static residential IP. |
| 17 | **AI site A opens but B does not** (e.g. Claude OK, Gemini blank / "not available" / endless sign-in) | see the step-by-step below | Route the service **and every dependent domain** through the AI group with `assign_ai_routes.py`; then `check_invariants.py` must show no AI FAIL. |
| 18 | New airport's nodes only show up in 🔧 手动选节点 | `curl -s 127.0.0.1:9090/providers/proxies` → node names | Names carry no region (e.g. `vless-reality`, `xray-front-…`): set `region:` on that airport (admin page dropdown / answers) so the provider gets a `🇺🇸 美国|`-style prefix; free/public lists also `shared: true` |
| 22 | **A site suddenly fails with a REJECT / "connection refused"** although nothing changed | `doctor.py --controller …` → "empty groups" | Every group has `empty-fallback: REJECT` (mihomo ≥ v1.19.27): when an airport subscription is empty or its filter matches nothing, the group rejects instead of silently going DIRECT (local IP). Refresh the airport subscription / fix the region filter. Older cores ignore the key (back to COMPATIBLE = DIRECT). |
| 23 | **DNS / sniffer / process rules differ from the profile** (FlClash 0.9.0+) | `doctor.py --profile <profile> --client-config ~/Library/Application\ Support/com.follow.clash/config.yaml` → "client overrides profile keys" (key names only) | FlClash 0.9.0 removed the per-profile DNS/NTP override switches: keys picked under **覆写** now apply to *every* profile. Un-pick DNS / NTP / 嗅探 / TUN overrides unless you mean them; keep **覆写 → 基础 → 查找进程 = 开**. A DNS override can send foreign names to CN resolvers. 实测 0.9.6：profile 里 `nameserver: #🏠 静态住宅` 被全局覆写替换成 `#🚀 默认代理`，运行时 `config.yaml` 才是生效值；关掉覆写或换客户端后会绑回住宅组，若住宅组不可达可能重演"开 TUN 断网"（见 live-baseline §4，建议直接改 profile 的 `nameserver`）。 |
| 21 | **An app won't connect under TUN** (UU远程 / 向日葵 / ToDesk / Tailscale / 腾讯会议 shows offline, can't connect, or falls back to a slow relay) | Is it a P2P / remote-desktop / mesh / meeting app? FlClash connections list: which rule and group does its traffic hit? | Put it in `direct-apps` (`PROCESS-NAME` + CN domains, DIRECT); turn the app's in-app proxy to **不使用代理**; FlClash 覆写 → 基础 → 查找进程 ON. See §21 below. |
| 24 | **A CLI says "not eligible / not available in your location" although the exit is a supported country** (Google Antigravity `agy`, and its `loadCodeAssist` / `Account ineligible`) | `https://policies.google.com/terms?hl=en` → `Country version`; if the account is a Play developer: Play Console → Manage account → Account details → `Legal name and address` | This is the **account region**, not the route. Nothing in the profile can fix it. Submit `https://policies.google.com/country-association-form` and stop rotating nodes. See §24 below. |

## 15 · Claude Code (and other CLIs): TUN, not proxy environment variables

**Default (recommended): TUN ON, System Proxy OFF, no proxy env, no base-URL relay.**
- With TUN the operating system routes every app through mihomo's rules, including CLIs and IDEs that ignore proxy settings. Claude Code then connects straight to `api.anthropic.com`, and the rules send it through the residential group. DNS is hijacked inside TUN (`dns-hijack: any:53`), so lookups don't leak to the local resolver.
- Remove `HTTPS_PROXY` / `HTTP_PROXY` / `ALL_PROXY` (any case) from `~/.zshrc`, `~/.bashrc`, PowerShell `$PROFILE` and IDE settings, then open a new terminal. `doctor.py` (section A) warns when any are set.
- Leave `ANTHROPIC_BASE_URL` unset.

**Why not `export HTTPS_PROXY=…`?** It works technically, but IPPure-style environment checks (S8, https://ippure.com/claude.html) explicitly flag two things:
- a proxy configured in the environment;
- an `ANTHROPIC_BASE_URL` relay or gateway.

Either one makes the setup look like a proxied or relayed client even when the exit IP is a clean residential one. TUN leaves no such trace in the process environment.

**Local gateway (explicit opt-in only).** Some users run a local gateway app and point `ANTHROPIC_BASE_URL=http://127.0.0.1:<port>` at it (see claude-code-gateway.md).
- Only do this if the user asks for it after hearing the caveat: it is detectable as a relay, and it adds a failure mode (`ECONNREFUSED` when the gateway isn't running, #11).
- Record the choice: `state.py choose claude_code_mode=gateway`.
- The default stays `claude_code_mode=tun`.

**Timezone and language.** IPPure also reports the system timezone (`Asia/Shanghai` / `Urumqi`) and the zh-first language list as residual signals. These are not network leaks; S8 documents the optional remediations.

## 17 · "AI site A opens, B does not" — step by step

Root cause seen in the wild: the Gemini page (`gemini.google.com`) was on the residential group, but `accounts.google.com`, `apis.google.com`, `ogs.google.com`, `play.google.com`, `*.clients6.google.com`, `*.googleapis.com`, `www.gstatic.com`, `lh3.googleusercontent.com`, `labs.google`… matched broad `google.com`/`gstatic.com`/MATCH rules that pointed at an airport **url-test** (often Hong Kong or Taiwan). One page, several exit countries → Google refuses or half-loads. Some gstatic hosts even went DIRECT via the CN-IP rule.

1. **Static: which rule does each dependent domain hit?**
   `python3 scripts/assign_ai_routes.py <profile> --ai-members '<residential group>' --dedicated openai='<OpenAI group>'` (no `-o` = report only) prints per host: rule #, target group, leaves. Anything `AUTO/DIRECT` or `WRONG-GROUP` is the bug. Add missing hosts to `references/ai-services.yaml` (`domain`/`domain_suffix`, plus `probe`).
2. **Live: what did the core actually do?** Copy the profile to an isolated test dir, replace the residential/OpenAI groups with `[REJECT]` (so no test traffic touches the residential IP), set `log-level: info`, `interface-name: <physical NIC>`, then `curl -x http://127.0.0.1:<test port> https://<host>/` for each host. Log lines `--> host:443 match <Rule> using <Group>[<node>]` show the real first match (including binary rule-sets the static report cannot read).
3. **Compare exit countries.** Every host of one service must show the same group. In the browser: DevTools → Network → failing requests; the client's connection list shows the chain per host.
4. **QUIC.** Browsers use HTTP/3 (UDP 443) to Google; residential SOCKS5 usually has no UDP, and UDP may match different rules. The catalog's `quic_block: true` adds `AND,((NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,…)),REJECT` so the browser falls back to TCP on the right path. Check the rule exists for every Google AI/auth domain.
5. **Cached region / session.** After fixing routes: close all tabs of the service, reapply the profile, reopen. If it still says unavailable: sign out, clear cookies for `google.com`/`gemini.google.com` (or test in a private window), then sign in again. Google may cache the account country for a while; do not hop countries while it settles.
6. **Client state.** Did the user actually reapply? FlClash's generated `config.yaml` (app support dir) must contain the new group (the residential group name (`🏠 美国住宅`)). Global mode bypasses rules entirely — use Rule mode.

### 18. "My pools still show in FlClash" / groups look different after an update
- Pools carry `hidden: true`; FlClash hides them in **rule** mode (global mode shows everything). The visible list is the select groups in `answers.yaml → group_names`.
- After renaming groups, FlClash forgets the per-group selection: reopen the profile and pick the residential line and the ChatGPT line again.
- Wizard/check uses the names in your `answers.yaml`; pass `--answers` to `check_invariants.py` / `assign_ai_routes.py` if you renamed anything (`RES_GROUP=` for `doctor.sh`).

### 19. Stripe / checkout pages go through the ChatGPT line
- The old blackmatrix7 OpenAI list contained `stripe.com` (and sentry/intercom/statsig/auth0…). Since v2026.10.17.2 the OpenAI list is MetaCubeX `geosite/openai.mrs` (OpenAI's own domains only); shared SaaS goes residential via explicit lines in `ai.yaml` hard_top. `RULE-SET,rg-stripe` / `rg-paypal` still come before `RULE-SET,openai` (check_invariants enforces it).
- Verify against the real lists: `python3 scripts/ruleset_snapshot.py profile.yaml -o /tmp/rs --shadow`, then `check_invariants.py … --providers /tmp/rs`.

### 20. LAN devices (printer, NAS, router page) unreachable with TUN on

`strict-route: true` (the default) stops other traffic from slipping past TUN, which is what keeps DNS and WebRTC from leaking.
On some systems it also blocks LAN access. Options, from least to most leak-prone:
- **Client toggle:**
  - FlClash: Settings → TUN → turn off strict route;
  - Clash Verge Rev: TUN settings → Strict Route off.
  The client setting overrides the profile in FlClash.
- **Profile:** set `tun: {strict_route: false}` in answers.yaml, then rebuild (or save in cfg-hub).
- Either way, run `acceptance.py` again afterwards. The DNS-leak and WebRTC items must stay green.

## 21 · An app won't connect under TUN (remote desktop, mesh VPN, meetings)

**Symptom.** TUN is on and websites work, but UU远程 / 向日葵 / ToDesk / RustDesk / Tailscale / ZeroTier / 腾讯会议 says the peer is offline, the connection times out, or it only works through a slow relay.

**Why.** These apps punch UDP holes peer-to-peer (STUN + direct UDP). When their traffic goes through an airport node, the peer sees the node's IP, the node usually has no usable UDP NAT for hole punching, and the app's own servers may geo-block the foreign exit. Typical findings on a Mac running FlClash (TUN, fake-ip, mixed-port 7890):
- the app has an **in-app proxy** pointed at `127.0.0.1:7890`, so ~20 connections enter the mixed port instead of TUN;
- its service domains (for UU远程: `netease.com`, `gameviewer.cn`) are not DIRECT and fall through to the default proxy or `MATCH`;
- only `163.com` / `126.net` were DIRECT, and `GEOIP,CN,DIRECT` / `MATCH` come last.

**Fix, step by step.**
1. **Identify it.** Is it a P2P / remote-desktop / mesh / meeting / game-accelerator app? FlClash → 连接 (connections): find its process, note the rule and group each connection hits. Anything other than `DIRECT` is the problem.
2. **Turn off the in-app proxy.** UU远程: 设置 → 网络 / 代理 → **不使用代理** (also for 向日葵 / ToDesk if a proxy was set). TUN already captures the app; an in-app proxy sends it through the mixed port and around the process rules' intent. Restart the app.
3. **Process lookup on.** The profile sets `find-process-mode: always`, but FlClash uses its own switch: **覆写 → 基础 → 查找进程 = 开**. Clash Verge Rev needs its service/TUN mode for process names.
4. **Check the module.** `modules/direct-apps.yaml` (default on) lists the apps by `PROCESS-NAME` and their CN service domains. If yours is missing, find the real name:
   - macOS: `ls /Applications/<App>.app/Contents/MacOS/` (also helpers under `Contents/XPCServices` / `Contents/Frameworks`), or `ps -axo comm | grep -i <app>`;
   - Windows: Task Manager → Details → Name (keep `.exe`);
   - Linux: `ps -eo comm | grep -i <app>`.
   Matching is case-insensitive. Add `PROCESS-NAME,<name>,DIRECT` to the module (or per tenant: `custom_rules.platform_a` in answers / the cfg-hub admin page), plus only **CN** service domains as `DOMAIN-SUFFIX,…,DIRECT`. Never add a domain an AI, Google or other foreign group uses — `scripts/tests/test_direct_apps.py` fails if you do.
5. **Rebuild / save, then refresh the subscription** in the client, quit and reopen the app, and confirm in the connections list that its traffic now shows `DIRECT`.

**Where the block sits.** `direct-apps` is in `platform_a` right after ai's payment rules: after every hard-top, ChatGPT, AI catalog, residential, LinkedIn, payment and IP-check rule, before the airport-group platform rules, `routing-cn-domain`, `GEOIP,CN` and `MATCH`. So an app on the list can still never pull Claude / ChatGPT / LinkedIn off their exits — those rules match first.

**Remote-desktop domains in fake-ip-filter.** `+.gameviewer.cn`, `+.gameviewer.com`, `+.uuyc.163.com`, `+.oray.com`, `+.oray.net`, `+.orayimg.com`, `+.todesk.com` resolve to real (CN) IPs so the apps don't see `198.18.x` addresses in their signalling. The STUN entries (`+.stun.*.*` …) stay.

**STUN hosts on the residential group.** A few public STUN hosts (`stun.l.google.com`, `stun.cloudflare.com`, `stun.miwifi.com` …) are routed to 🏠 on purpose (WebRTC leak protection) and come *before* direct-apps. An app that uses one of them for NAT discovery gets the residential exit for that lookup; the residential SOCKS5 has no UDP, so the lookup fails and the app falls back to its own STUN/relay. That is expected; don't move those rules.

**Phones and TV.**
- iOS (Shadowrocket, Clash Mi, Stash): the system hides the process, so `PROCESS-NAME` never matches; only the domain lines apply. If a remote app still fails, use the client's per-app / domain DIRECT option or pause the VPN while using it.
- Android (FlClash): mihomo matches **package names**, not desktop process names; the module lists none, so only the domain lines apply. Use FlClash → 访问控制 (per-app bypass) to exclude the app from the VPN.
- Routers / OpenWrt: process lookup only sees the router's own processes; set `find-process-mode: off` there if you like.

**Steam.** No process rule (`steam.exe` also carries store / community traffic, which stays on the proxy); only the content-download CDN domains `steamcontent.com` / `steamchina.com` are DIRECT.

## 24 · "Not available in your location" although the exit is a supported country — the account region

**Symptom.** `agy` (Google Antigravity CLI) fails with `Eligibility check failed: Your current account is not eligible for Antigravity, because it is not currently available in your location`. Gemini or other Google apps on the same account may still work. Changing groups, changing the residential exit, or switching airports changes nothing.

**Why.** Antigravity does not gate on the request IP alone: it checks the **region associated with the Google account** — the `Country version` shown on the Terms of Service page. When that region is an unsupported one (mainland China, and per the current support list also RU / IR / KP / SY / CU — re-check the list before quoting it), `daily-cloudcode-pa.googleapis.com/v1internal:loadCodeAssist` answers `Account ineligible` on **every** exit, and `server_oauth.go:133` prints it.

Verified pattern (2026-12, one macOS host, mihomo TUN + fake-ip):

- the general exit was a US static-residential IP (`cdn-cgi/trace` → `loc=US`), and Google-localized pages came back as `google.co.jp`, i.e. Google-side geo read JP — a supported country;
- seven different exits were exercised — US residential, US VPS (VLESS/Reality), JP, TW, plus auto-asia — and all of them returned either `ineligible` (route reachable, server-side refusal) or `EOF` (path blocked);
- identical failures across unrelated exits is the tell: a routing fault would be exit-specific, an account gate is not.

**Read the two fields.**

1. `https://policies.google.com/terms?hl=en` → `Country version: <region>`. That is the authoritative field.
2. If the same account owns a Play developer account: Play Console → **Manage account → Account details → Legal name and address**. That record is real-name verified and carries its own country code; it is not the same field as (1), but it is a hard, documented address for the same identity.

**How a region becomes CN without the user ever typing it** (both observed on the same account):

- **Inference.** Per Google's own FAQ, a new account inherits the region where it was created; an account older than a year uses "the region from which you usually access Google services — typically where you've spent the most time in the last year". Moving updates it automatically in about a year. This is why swapping to a US exit today does not move the field.
- **Developer identity.** A Play developer legal address is a separate verified record. Nothing published says it *sets* the ToS region, so do not claim that; say instead that it is a second, harder CN signal that makes any "I am actually in the US" appeal harder to win.

**Handling order.** Do these in sequence; do not skip to step 3.

1. Read `Country version`. If it is an unsupported region, **stop touching nodes, groups, `RULE-SET`s and `PROCESS-NAME` rules** — none of them can change it.
2. Check whether a Play developer legal address exists, and record what it says.
3. Submit `https://policies.google.com/country-association-form` — choose the region and, where the form asks for one, the subregion (US states are required). Tick the honest reason: `I frequently use a Virtual Private Network (VPN)` is listed by Google's FAQ as one of the normal causes of a region mismatch. Never tick `I live here` unless it is true — a false declaration is the one thing here that can actually damage the account.
4. Wait for the email (typically 30 minutes to 24 hours). Every retry in the meantime only logs one more `ineligible`; it proves nothing and helps nobody.
5. After approval: quit and re-authenticate the CLI / app.
6. Re-check billing before the next renewal: the contracting entity follows the region (e.g. Google LLC for US), so a card issued in the old country can fail. That is a **payment failure, not a ban**.

**Do not.**

- change the Play legal address "to fix this" — it needs proof documents, triggers address verification, and can interrupt merchant payouts;
- promise the user the account will not be banned, and do not describe a region change as risk-free: it moves the ToS entity and can affect subscriptions;
- treat Colab as the same gate. Colab is IP / export-control based, so the account region neither fixes nor breaks it — test it directly from the intended exit (`curl -sI https://colab.research.google.com/`) before blaming the account.

**Triage pair.** Run both, then compare:

```sh
curl -s https://www.cloudflare.com/cdn-cgi/trace | grep -E '^(ip|loc)='
curl -s https://www.google.com/ | grep -oE 'google\.(com|co)\.[a-z]{2}' | sort -u
```

- The two disagree → Google traffic is on a different group than general traffic. Fix the rule split first (that is a real routing bug, and it also means Google sees a country you did not intend).
- The two agree and the service still refuses → it is the account field. Go to step 1 above.

**Timeline forensics (useful when the user insists "it worked last week").** Google's own log under `~/.gemini/antigravity-cli/log/cli-*.log` dates the change without guessing:

```sh
for f in cli-*.log; do echo "$f inel=$(grep -c 'Account ineligible' "$f")"; done
grep -h 'Your location is not eligible' cli-*.log | head   # older AICode 403 + falling back to CCPA
```

A row of zeros followed by a wall of ones gives the exact first-failure log and therefore the minute it started. If the `Language server version` is identical on both sides of that line, the change was server-side and no local edit caused it — say so plainly instead of hunting a culprit.


