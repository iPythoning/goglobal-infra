#!/usr/bin/env bash
# Validate a rendered profile with an ISOLATED mihomo (never the running client core).
# Usage: validate.sh PROFILE.yaml VALUES.env [MIHOMO_BIN]
# The test dir must be separate from the client's own directory (provider caches are not shared).
set -euo pipefail
PROFILE=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); VALUES=$2; BIN=${3:-${MIHOMO_BIN:-mihomo}}
HERE=$(cd "$(dirname "$0")" && pwd)
echo "== core version (needs go1.26+ build for X25519MLKEM768 Reality)"; "$BIN" -v | head -1
"$BIN" -v | grep -Eq 'go1\.(2[6-9]|[3-9][0-9])' || echo "WARN: core is not a go1.26+ build — Reality with support-x25519mlkem768 may fail"
echo "== static invariants"; python3 "$HERE/check_invariants.py" "$PROFILE" "$VALUES"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/ggpr-validate.XXXX"); cp "$PROFILE" "$WORK/p.yaml"
echo "== mihomo -t in $WORK (rule/proxy providers may be fetched once into this temp dir)"
"$BIN" -d "$WORK" -f "$WORK/p.yaml" -t
