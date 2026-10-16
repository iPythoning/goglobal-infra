#!/usr/bin/env bash
# Thin wrapper (logic in validate.py, which also runs on Windows without bash).
# Usage: validate.sh PROFILE.yaml VALUES.env [MIHOMO_BIN] [ANSWERS.yaml] [--fetch-core]
[ $# -ge 2 ] || { echo "usage: validate.sh PROFILE VALUES [MIHOMO_BIN] [ANSWERS] [--fetch-core]" >&2; exit 2; }
exec python3 "$(cd "$(dirname "$0")" && pwd)/validate.py" "$@"
