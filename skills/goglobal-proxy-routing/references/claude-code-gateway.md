# Claude Code: ANTHROPIC_BASE_URL / local gateway

Symptom: `API Error: Unable to connect to API (ECONNREFUSED)` and `ANTHROPIC_BASE_URL=http://127.0.0.1:${LOCAL_GATEWAY_PORT}`.

1. Find the base URL: `echo $ANTHROPIC_BASE_URL; grep -R ANTHROPIC_BASE_URL ~/.claude/settings.json ~/.zshrc ~/.bash_profile 2>/dev/null`
2. Is anything listening? `lsof -nP -iTCP:${LOCAL_GATEWAY_PORT} -sTCP:LISTEN`
3. Nothing → the local gateway app (the one that owns that port) is not running. Start it (`open -a "<Gateway App>"`), confirm the port listens, retry. Add it to Login Items so it survives reboots.
4. If you do not use a gateway, unset `ANTHROPIC_BASE_URL` so Claude Code talks to the API directly (through the residential path via rules).
5. The gateway's own upstream must still follow the Claude invariant: its outbound to Anthropic has to hit the residential group (`group_names.residential`, default `🏠 美国住宅`) (TUN mode or proxy env for the gateway process).
