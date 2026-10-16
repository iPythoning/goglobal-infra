#!/usr/bin/env bash
# Thin wrapper (logic in chatgpt_reconnect.py, which also runs on Windows without bash). Usage: chatgpt_reconnect.sh [--fix] [--restart-app]
exec python3 "$(cd "$(dirname "$0")" && pwd)/chatgpt_reconnect.py" "$@"
