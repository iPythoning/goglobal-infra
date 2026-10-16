#!/usr/bin/env bash
# One-click ChatGPT / Codex reconnect diagnosis + fix (macOS first; Linux mostly works).
# Default = diagnose only. Add --fix to apply the safe local fixes, --restart-app to relaunch the ChatGPT app.
# Env: PROXY=http://127.0.0.1:7890 (client mixed port)  CHATGPT_EXPECTED_IP=<US VPS IPv4>
#      CONTROLLER=http://127.0.0.1:9090 CONTROLLER_SECRET=...  (optional; FlClash usually has none)
#      PROFILE=<active profile yaml>  CODEX_CONFIG=~/.codex/config.toml
set -uo pipefail
FIX=0; RESTART=0; for a in "$@"; do [ "$a" = --fix ] && FIX=1; [ "$a" = --restart-app ] && RESTART=1; done
PROXY=${PROXY:-http://127.0.0.1:7890}; CODEX_CONFIG=${CODEX_CONFIG:-$HOME/.codex/config.toml}
ok(){ echo "  [OK]  $*"; }; bad(){ echo "  [FAIL] $*"; }; info(){ echo "  [..]  $*"; }
echo "1) proxy port reachable: $PROXY"
curl -s -o /dev/null --max-time 5 -x "$PROXY" https://www.gstatic.com/generate_204 && ok "proxy answers" || bad "proxy not answering — is the client running / system proxy or TUN on?"
echo "2) ChatGPT exit (chatgpt.com/cdn-cgi/trace through the client rules)"
T=$(curl -s --max-time 10 -x "$PROXY" https://chatgpt.com/cdn-cgi/trace || true)
IP=$(echo "$T" | sed -n 's/^ip=//p'); LOC=$(echo "$T" | sed -n 's/^loc=//p')
if [ -z "$IP" ]; then bad "no trace (blocked / timeout)"; else
  info "exit ip=$IP loc=$LOC"
  case "$LOC" in HK|CN|MO) bad "ChatGPT is exiting in $LOC (unsupported) — OpenAI group / backup must exclude 香港";; *) ok "region $LOC";; esac
  [ -n "${CHATGPT_EXPECTED_IP:-}" ] && { [ "$IP" = "$CHATGPT_EXPECTED_IP" ] && ok "matches expected fixed IP" || bad "not the expected fixed IP (OpenAI group switched to backup?)"; }
fi
echo "3) profile rules (QUIC reject + OpenAI rule-set first)"
if [ -n "${PROFILE:-}" ] && [ -f "$PROFILE" ]; then
  grep -q "(DST-PORT,443),(DOMAIN-SUFFIX,chatgpt.com)),REJECT" "$PROFILE" && ok "QUIC/UDP443 reject for chatgpt.com" || bad "missing QUIC reject — UDP/QUIC flaps cause 'reconnecting' loops"
  grep -q "^- RULE-SET,openai," "$PROFILE" && ok "openai rule-set present" || bad "no openai rule-set"
else info "set PROFILE=<active profile yaml> to check rules"; fi
echo "4) stale local bridge / base_url overrides in $CODEX_CONFIG"
if [ -f "$CODEX_CONFIG" ]; then
  grep -nE '^[[:space:]]*[A-Za-z_]*(base_url|proxy|bridge)[A-Za-z_]*[[:space:]]*=.*(127\.0\.0\.1|localhost):[0-9]+' "$CODEX_CONFIG" | while IFS=: read -r ln rest; do
    PORT=$(echo "$rest" | grep -oE '(127\.0\.0\.1|localhost):[0-9]+' | head -1 | cut -d: -f2)
    if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then ok "line $ln -> port $PORT is listening"
    else bad "line $ln points at dead local port $PORT"
      if [ $FIX = 1 ]; then cp -p "$CODEX_CONFIG" "$CODEX_CONFIG.bak-reconnect-$(date +%Y%m%d-%H%M%S)"; sed -i.tmp "${ln}s/^/# disabled by chatgpt_reconnect: /" "$CODEX_CONFIG" && rm -f "$CODEX_CONFIG.tmp"; ok "commented out (backup kept)"; fi
    fi; done
else info "no codex config"; fi
echo "5) DNS cache"
if [ $FIX = 1 ] && [ "$(uname)" = Darwin ]; then info "flushing macOS DNS cache (sudo may prompt)"; sudo dscacheutil -flushcache && sudo killall -HUP mDNSResponder && ok flushed; else info "run with --fix to flush"; fi
echo "6) stale OpenAI connections (only if a controller is available)"
if [ -n "${CONTROLLER:-}" ]; then
  H=(); [ -n "${CONTROLLER_SECRET:-}" ] && H=(-H "Authorization: Bearer $CONTROLLER_SECRET")
  IDS=$(curl -s "${H[@]}" "$CONTROLLER/connections" | python3 -c 'import sys,json;d=json.load(sys.stdin);print(" ".join(c["id"] for c in d.get("connections") or [] if any(k in (c["metadata"].get("host") or "") for k in ("openai","chatgpt","oaistatic","oaiusercontent"))))' 2>/dev/null)
  info "OpenAI connections: $(echo $IDS | wc -w)"
  [ $FIX = 1 ] && for i in $IDS; do curl -s -X DELETE "${H[@]}" "$CONTROLLER/connections/$i" >/dev/null; done && [ $FIX = 1 ] && ok "closed OpenAI connections only"
else info "no CONTROLLER set (FlClash: toggle the profile or reopen the app instead)"; fi
if [ $RESTART = 1 ] && [ "$(uname)" = Darwin ]; then echo "7) restarting ChatGPT app"; osascript -e 'quit app "ChatGPT"' 2>/dev/null; sleep 2; open -a ChatGPT && ok relaunched; fi
