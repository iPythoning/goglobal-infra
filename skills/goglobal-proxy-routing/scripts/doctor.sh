#!/usr/bin/env bash
# Item-by-item troubleshooting. Default never touches the residential path.
# Env: RES_GROUP (residential group name, default from answers: 🏠 美国住宅)
# Usage: doctor.sh [--include-residential]
# Env: PROXY=http://127.0.0.1:7890 MIHOMO_BIN=... PROFILE=... CLIENT_CONFIG=<client generated config> RESIDENTIAL_EXIT_IP=... CHATGPT_EXPECTED_IP=...
set -uo pipefail
RES=0; [ "${1:-}" = --include-residential ] && RES=1
PROXY=${PROXY:-http://127.0.0.1:7890}
ok(){ echo "  [OK]  $*"; }; bad(){ echo "  [FAIL] $*"; }; info(){ echo "  [..]  $*"; }
C(){ curl -s --max-time 12 -x "$PROXY" -A "Mozilla/5.0" "$@"; }
echo "A. client & core"
[ -n "${MIHOMO_BIN:-}" ] && { V=$("$MIHOMO_BIN" -v | head -1); info "$V"; echo "$V" | grep -Eq 'go1\.(2[6-9]|[3-9][0-9])' && ok "go1.26+ core" || bad "core older than go1.26 — Reality+X25519MLKEM768 fails (Clash Verge Rev bundled core / service core)"; }
[ "$(uname)" = Darwin ] && { scutil --proxy | grep -E "HTTPSEnable|HTTPSPort" | tr '\n' ' '; echo; }
echo "B. proxy port"; C -o /dev/null -w "%{http_code}\n" https://www.gstatic.com/generate_204 | grep -q 204 && ok "mixed port works" || bad "mixed port $PROXY not working"
echo "C. config"
if [ -n "${PROFILE:-}" ]; then
  grep -q '^  fallback:' "$PROFILE" && bad "dns.fallback present" || ok "no dns.fallback"
  grep -q 'respect-rules: true' "$PROFILE" && ok "respect-rules" || bad "dns.respect-rules not true"
  grep -q '^- DOMAIN-SUFFIX,linkedin.com,' "$PROFILE" && ok "LinkedIn rule present" || bad "no LinkedIn rule"
fi
if [ -n "${CLIENT_CONFIG:-}" ]; then  # e.g. FlClash: ~/Library/Application Support/com.follow.clash/config.yaml (generated on apply)
  grep -qF "${RES_GROUP:-🏠 美国住宅}" "$CLIENT_CONFIG" && ok "client running config contains the AI group (profile was reapplied)" || bad "client running config has no AI group — the new profile has NOT been reapplied"
  grep -q 'mode: *"*global' "$CLIENT_CONFIG" && bad "client is in Global mode (rules bypassed)" || ok "not in Global mode"
fi
echo "D. ChatGPT (fixed VPS IP)"
T=$(C https://chatgpt.com/cdn-cgi/trace); IP=$(echo "$T" | sed -n 's/^ip=//p'); LOC=$(echo "$T" | sed -n 's/^loc=//p'); info "ip=$IP loc=$LOC"
[ -n "${CHATGPT_EXPECTED_IP:-}" ] && { [ "$IP" = "$CHATGPT_EXPECTED_IP" ] && ok "expected" || bad "unexpected ChatGPT exit"; }
echo "E. TikTok (must not be HK; region should match your account)"
B=$(C -L https://www.tiktok.com/explore); echo "$B" | grep -q "discontinued operating TikTok in Hong Kong" && bad "TikTok exiting via Hong Kong" || info "region=$(echo "$B" | grep -oE '"region":"[A-Z]{2}"' | head -1)"
echo "F. Netflix region"; info "$(C -o /dev/null -w '%{http_code} %{redirect_url}' https://www.netflix.com/title/70143836)  (301 to /xx/ = region xx, 200 = US, 404 = not unlocked)"
echo "G. YouTube / Google reachable"; C -o /dev/null -w "%{http_code}\n" https://www.youtube.com/ | grep -q 200 && ok youtube || bad youtube
echo "H. CN direct"; curl -s -o /dev/null --max-time 6 -w "%{http_code}\n" https://www.baidu.com | grep -qE "200|30" && ok "baidu direct" || bad "baidu"
echo "I. Claude Code gateway (ANTHROPIC_BASE_URL)"
if [ -n "${ANTHROPIC_BASE_URL:-}" ]; then
  HP=$(echo "$ANTHROPIC_BASE_URL" | sed -E 's#^[a-z]+://##; s#/.*##'); PORT=${HP##*:}
  case "$HP" in 127.0.0.1:*|localhost:*) lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1 && ok "local gateway on :$PORT listening" || bad "ECONNREFUSED cause: nothing listens on :$PORT — start the gateway app (and add it to Login Items)";; *) info "remote base url $HP";; esac
else info "ANTHROPIC_BASE_URL not set"; fi
if [ $RES = 1 ]; then
  echo "J. residential exit (sends ONE request through the Claude group via ipinfo rule)"
  R=$(C https://ipinfo.io/ip); info "ipinfo via Claude rule = $R"
  [ -n "${RESIDENTIAL_EXIT_IP:-}" ] && { [ "$R" = "$RESIDENTIAL_EXIT_IP" ] && ok "Claude/LinkedIn path exits at the residential IP" || bad "residential mismatch"; }
  L=$(C -o /dev/null -w '%{redirect_url}' https://www.linkedin.com/); echo "$L" | grep -q linkedin.cn && bad "LinkedIn redirects to linkedin.cn" || ok "LinkedIn not redirected to .cn"
else echo "J. residential checks skipped (add --include-residential)"; fi
