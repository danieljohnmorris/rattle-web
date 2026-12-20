#!/usr/bin/env bash
# Copyright 2026 Daniel Morris
# SPDX-License-Identifier: Apache-2.0
# Live curl HTTPS/2 (TLS 1.3 + ALPN h2) + HTTP/1.1 + 413 body-limit + 429 rate-limit test for `rattle-web`.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CURL_BIN="/opt/homebrew/opt/curl/bin/curl"
if [[ ! -x "$CURL_BIN" ]]; then CURL_BIN="curl"; fi

cd "$ROOT"
python3 scripts/build.py examples/verified_api/src/main.rt --target arm64-macos -o build/verified_api-arm64-macos

PIDS=()
cleanup() {
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT

# 1. Start HTTPS/2 server (TLS 1.3 + ALPN h2, max-body=16, rate-limit=4)
"$ROOT/build/verified_api-arm64-macos" --port 19443 --tls --max-body 16 --rate-limit 4 >/tmp/rattle_web_h2.log 2>&1 &
PIDS+=($!)
for _ in $(seq 1 40); do grep -q READY /tmp/rattle_web_h2.log 2>/dev/null && break; sleep 0.1; done

echo "[curl] 1/5 HTTPS/2 GET /health (TLS 1.3 + ALPN h2)..."
out1="$("$CURL_BIN" -sk --http2 --tlsv1.3 -w "\n%{http_code} %{http_version}" https://127.0.0.1:19443/health)"
echo "  $out1"
echo "$out1" | grep -q '{"protocol":"HTTP/2"}'
echo "$out1" | grep -q '200 2'

echo "[curl] 2/5 HTTPS/2 static-over-param /users/me vs /users/42..."
out2="$("$CURL_BIN" -sk --http2 --tlsv1.3 https://127.0.0.1:19443/users/me)"
out3="$("$CURL_BIN" -sk --http2 --tlsv1.3 https://127.0.0.1:19443/users/42)"
echo "  /users/me -> $out2"
echo "  /users/42 -> $out3"
echo "$out2" | grep -q '"static-me"'
echo "$out3" | grep -q '"42"'

echo "[curl] 3/5 HTTPS/2 POST /echo > 16B -> proved 413 Payload Too Large..."
code413="$("$CURL_BIN" -sk --http2 --tlsv1.3 -o /dev/null -w "%{http_code}" -X POST --data "0123456789abcdef_TOO_BIG" https://127.0.0.1:19443/echo)"
echo "  POST >16B -> HTTP $code413"
[[ "$code413" == "413" ]]

echo "[curl] 4/5 HTTPS/2 exceeding burst cap -> proved 429 Too Many Requests..."
"$CURL_BIN" -sk --http2 --tlsv1.3 -o /dev/null https://127.0.0.1:19443/health || true
code429="$("$CURL_BIN" -sk --http2 --tlsv1.3 -o /dev/null -w "%{http_code}" https://127.0.0.1:19443/health)"
echo "  over-burst GET -> HTTP $code429"
[[ "$code429" == "429" ]]

# 2. Start HTTP/1.1 server
"$ROOT/build/verified_api-arm64-macos" --port 19080 --max-body 64 --rate-limit 100 >/tmp/rattle_web_h1.log 2>&1 &
PIDS+=($!)
for _ in $(seq 1 40); do grep -q READY /tmp/rattle_web_h1.log 2>/dev/null && break; sleep 0.1; done

echo "[curl] 5/5 HTTP/1.1 POST /echo..."
out5="$("$CURL_BIN" -s --http1.1 -X POST --data "rattle-stack" http://127.0.0.1:19080/echo)"
echo "  $out5"
echo "$out5" | grep -q '{"echo":"rattle-stack"}'

echo "[curl] PASS: 5/5 live HTTPS/2 (TLS 1.3 + ALPN h2) + HTTP/1.1 + 413 + 429 interop checks!"
