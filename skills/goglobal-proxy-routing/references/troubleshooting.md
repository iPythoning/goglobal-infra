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
| 7 | ChatGPT "reconnecting…" loops | `python3 scripts/chatgpt_reconnect.py` | QUIC reject rules; OpenAI group on the fixed VPS; comment out dead local bridge `base_url` in `~/.codex/config.toml` (`--fix`); `--restart-app`. |
| 8 | ChatGPT says unsupported region | `curl -s -x ${PROXY} https://chatgpt.com/cdn-cgi/trace \| grep -E 'ip=\|loc='` | `loc` must not be HK/CN; backup group must exclude 香港. |
| 9 | TikTok shows "discontinued in Hong Kong" or wrong country | `curl -sL -x ${PROXY} https://www.tiktok.com/explore \| grep -o '"region":"[A-Z]*"'` | TikTok group must not reach HK; re-probe nodes (some IPs geolocate to BR/AE). |
| 10 | Netflix proxy error / wrong catalog | `curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' -x ${PROXY} https://www.netflix.com/title/70143836` | Pick a region that returns 301 to `/xx/` (or 200 = US). |
| 11 | Claude Code `ECONNREFUSED 127.0.0.1:<port>` | `echo $ANTHROPIC_BASE_URL`; `doctor.py` section I | You opted into a local gateway and it is not running: start it (Login Items), **or** go back to the default: `unset ANTHROPIC_BASE_URL` and use TUN (see #15). |
| 12 | Subscriptions not updating | provider `interval`, `proxy:` field; `curl -sI <sub url>` from the same network | Airport URL blocked → let the provider download via a proxy group (`proxy:`). |
| 13 | Rule sets missing | client log "rule provider … failed" | raw.githubusercontent.com blocked on first load: retry with system proxy on, or switch to a jsDelivr mirror URL. |
| 14 | Everything slow at night | `node_probe.py` latency; `·稳定` group shows which entry | url-test retests every 300 s; switch the platform group to another region if one zone is down. |
| 15 | System traffic bypasses the proxy / Claude Code flagged | `doctor.py` sections A + B2 (System Proxy state, proxy env vars, direct-path exit) | **TUN ON + System Proxy OFF**, then remove proxy env vars and base-URL relays from your shell profile. Do **not** export `HTTPS_PROXY` for Claude Code. See §15 below. |
| 16 | IP checker shows datacenter for "residential" airport node | ipinfo org / ASN | An airport label "住宅" is not proof; keep Claude on your own static residential IP. |
| 17 | **AI site A opens but B does not** (e.g. Claude OK, Gemini blank / "not available" / endless sign-in) | see the step-by-step below | Route the service **and every dependent domain** through the AI group with `assign_ai_routes.py`; then `check_invariants.py` must show no AI FAIL. |
| 18 | New airport's nodes only show up in 🔧 手动选节点 | `curl -s 127.0.0.1:9090/providers/proxies` → node names | Names carry no region (e.g. `vless-reality`, `xray-front-…`): set `region:` on that airport (admin page dropdown / answers) so the provider gets a `🇺🇸 美国|`-style prefix; free/public lists also `shared: true` |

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
- blackmatrix7's OpenAI list contains `stripe.com`. `RULE-SET,rg-stripe` / `rg-paypal` must come before `RULE-SET,openai` (check_invariants enforces it).

### 20. LAN devices (printer, NAS, router page) unreachable with TUN on

`strict-route: true` (the default) stops other traffic from slipping past TUN, which is what keeps DNS and WebRTC from leaking.
On some systems it also blocks LAN access. Options, from least to most leak-prone:
- **Client toggle:**
  - FlClash: Settings → TUN → turn off strict route;
  - Clash Verge Rev: TUN settings → Strict Route off.
  The client setting overrides the profile in FlClash.
- **Profile:** set `tun: {strict_route: false}` in answers.yaml, then rebuild (or save in cfg-hub).
- Either way, run `acceptance.py` again afterwards. The DNS-leak and WebRTC items must stay green.
