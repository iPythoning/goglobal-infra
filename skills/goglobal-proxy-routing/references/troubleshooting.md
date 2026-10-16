# Troubleshooting checklist / 逐项排查

Run `scripts/doctor.sh` first (set `PROXY`, `PROFILE`, `MIHOMO_BIN`, `CHATGPT_EXPECTED_IP`, `RESIDENTIAL_EXIT_IP`). Then go item by item. `${PROXY}` = client mixed port, e.g. `http://127.0.0.1:7890`.

| # | symptom | check | fix |
|---|---|---|---|
| 1 | Profile change has no effect | Is the edited file the **current** profile? FlClash: `plutil -p ~/Library/Preferences/com.follow.clash.plist \| grep currentProfileId` | Edit `<currentProfileId>.yaml`; then re-select the profile / reopen FlClash (no external reload). |
| 2 | Reality nodes all time out after server upgrade | `<core> -v` shows `go1.22`? | Xray ≥ 26.9.8 + `support-x25519mlkem768: true` needs a go1.26 mihomo. Clash Verge Rev: replace app core **and** service core (see clients.md). |
| 3 | Config rejected | `bash scripts/validate.sh profile.yaml values.env <mihomo>` | Fix the reported line; never test inside the live client dir. |
| 4 | Claude/LinkedIn/payments not on residential IP | `python3 scripts/check_invariants.py profile.yaml values.env`; live (consented): `curl -s -x ${PROXY} https://ipinfo.io/ip` (ipinfo is routed to the Claude group) | Remove any option not exiting at the residential IP; reselect `🇺🇸 Claude`. |
| 5 | LinkedIn opens linkedin.cn | `curl -s -o /dev/null -w '%{redirect_url}\n' -x ${PROXY} https://www.linkedin.com/` | LinkedIn rules must be first and point to `🇺🇸 US-住宅·直连`; clear linkedin cookies. |
| 6 | DNS leak | `grep -n fallback profile.yaml` (must be empty); ipleak/dnsleaktest show only foreign resolvers | Use the DNS block in architecture.md; browser Secure DNS off or set to the same; `ipv6: false`. |
| 7 | ChatGPT "reconnecting…" loops | `bash scripts/chatgpt_reconnect.sh` | QUIC reject rules; OpenAI group on the fixed VPS; comment out dead local bridge `base_url` in `~/.codex/config.toml` (`--fix`); `--restart-app`. |
| 8 | ChatGPT says unsupported region | `curl -s -x ${PROXY} https://chatgpt.com/cdn-cgi/trace \| grep -E 'ip=\|loc='` | `loc` must not be HK/CN; backup group must exclude 香港. |
| 9 | TikTok shows "discontinued in Hong Kong" or wrong country | `curl -sL -x ${PROXY} https://www.tiktok.com/explore \| grep -o '"region":"[A-Z]*"'` | TikTok group must not reach HK; re-probe nodes (some IPs geolocate to BR/AE). |
| 10 | Netflix proxy error / wrong catalog | `curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' -x ${PROXY} https://www.netflix.com/title/70143836` | Pick a region that returns 301 to `/xx/` (or 200 = US). |
| 11 | Claude Code `ECONNREFUSED 127.0.0.1:<port>` | `echo $ANTHROPIC_BASE_URL; lsof -nP -iTCP:<port> -sTCP:LISTEN` | Start the local gateway app; add it to Login Items. See claude-code-gateway.md. |
| 12 | Subscriptions not updating | provider `interval`, `proxy:` field; `curl -sI <sub url>` from the same network | Airport URL blocked → let the provider download via a proxy group (`proxy:`). |
| 13 | Rule sets missing | client log "rule provider … failed" | raw.githubusercontent.com blocked on first load: retry with system proxy on, or switch to a jsDelivr mirror URL. |
| 14 | Everything slow at night | `node_probe.py` latency; `·稳定` group shows which entry | url-test retests every 300 s; switch the platform group to another region if one zone is down. |
| 15 | System traffic bypasses the proxy | macOS `scutil --proxy`; TUN on? apps ignoring system proxy (CLI tools) | Use TUN, or export `HTTPS_PROXY=${PROXY}` for CLIs. |
| 16 | IP checker shows datacenter for "residential" airport node | ipinfo org / ASN | An airport label "住宅" is not proof; keep Claude on your own static residential IP. |
