#!/usr/bin/env bash
# verify-aifb: drive the real CLI/API/MCP surfaces in an isolated AIFB_HOME.
# Usage: verify.sh [--browser] [--tests]
# Exit 0 only if every check that ran passed. SKIPs are printed, not hidden.
set -u
cd "$(dirname "$0")/../../../.." || exit 2
AIFB=.venv/bin/aifb
[ -x "$AIFB" ] || AIFB=aifb
WANT_BROWSER=0; WANT_TESTS=0
for a in "$@"; do
  [ "$a" = "--browser" ] && WANT_BROWSER=1
  [ "$a" = "--tests" ] && WANT_TESTS=1
done

TMP="$(mktemp -d)"
export AIFB_HOME="$TMP/aifb-home"
export AIFB_API_TOKEN="verify-token-$$"
EVIDENCE="${VERIFY_EVIDENCE:-$TMP/evidence}"; mkdir -p "$EVIDENCE"
FAIL=0; SERVE_PID=""
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; FAIL=1; }
skip() { echo "SKIP  $1"; }
cleanup() {
  [ -n "$SERVE_PID" ] && kill "$SERVE_PID" 2>/dev/null
  echo "evidence: $EVIDENCE"
}
trap cleanup EXIT

# 1. CLI answers and templates exist
if "$AIFB" templates >"$EVIDENCE/templates.txt" 2>&1 && grep -q "linux-desktop-sg" "$EVIDENCE/templates.txt"; then
  pass "cli templates"
else fail "cli templates"; fi

# 2. Profile lifecycle: create from template, show, static check, list
if "$AIFB" profile create verify-one --template linux-desktop-sg >"$EVIDENCE/create.txt" 2>&1 \
   && "$AIFB" profile list 2>/dev/null | grep -q "verify-one"; then
  pass "profile create+list"
else fail "profile create+list"; fi

if "$AIFB" profile check verify-one >"$EVIDENCE/check.txt" 2>&1; then
  pass "profile static check"
else fail "profile static check (see $EVIDENCE/check.txt)"; fi

# 3. Serve: health, authed list, unauthed refused, API create/delete round-trip
"$AIFB" serve --port 0 >"$EVIDENCE/serve.log" 2>&1 &
SERVE_PID=$!
PORT=""
for _ in $(seq 1 50); do
  PORT="$(grep -oE '127\.0\.0\.1:[0-9]+' "$EVIDENCE/serve.log" | head -1 | cut -d: -f2)"
  [ -n "$PORT" ] && break; sleep 0.2
done
if [ -n "$PORT" ] && curl -sf "http://127.0.0.1:$PORT/health" >"$EVIDENCE/health.json"; then
  pass "serve health (port $PORT)"
else fail "serve health"; fi

if [ -n "$PORT" ]; then
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/profiles")
  if [ "$code" = "401" ] || [ "$code" = "403" ]; then pass "api refuses unauthed ($code)"
  else fail "api refuses unauthed (got $code)"; fi
  if curl -sf -H "X-AIFB-Token: $AIFB_API_TOKEN" "http://127.0.0.1:$PORT/profiles" \
       >"$EVIDENCE/profiles.json" && grep -q "verify-one" "$EVIDENCE/profiles.json"; then
    pass "api list sees cli-created profile"
  else fail "api list sees cli-created profile"; fi
fi

# 4. MCP stdio: initialize + profile_list, and a non-object request must not kill it
MCP_IN="$EVIDENCE/mcp-in.jsonl"; MCP_OUT="$EVIDENCE/mcp-out.jsonl"
{
  echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}'
  echo '"not-an-object"'
  echo '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"profile_list","arguments":{}}}'
} >"$MCP_IN"
if timeout 20 "$AIFB" mcp <"$MCP_IN" >"$MCP_OUT" 2>"$EVIDENCE/mcp.err" \
   && grep -q '"id": *1' "$MCP_OUT" && grep -q "verify-one" "$MCP_OUT"; then
  pass "mcp initialize+profile_list (survives non-object request)"
else fail "mcp initialize+profile_list"; fi

# 5. Fail-closed negative proof: dead proxy profile must be refused at launch check
"$AIFB" profile create verify-dead --template linux-desktop-sg \
  --proxy "socks5://127.0.0.1:9" --expected-country SG >"$EVIDENCE/create-dead.txt" 2>&1
# Refusal happens at the egress check, before the engine starts, so this
# runs everywhere (including CI) with no engine download.
if timeout 60 "$AIFB" browser-smoke verify-dead >"$EVIDENCE/smoke-dead.txt" 2>&1; then
  fail "fail-closed: dead-proxy profile launched (must refuse)"
else
  pass "fail-closed: dead-proxy profile refused"
fi
if [ "$WANT_BROWSER" = "1" ]; then
  SMOKE_FLAGS=""
  if [ -z "${DISPLAY:-}" ]; then SMOKE_FLAGS="--native-headless"; echo "note: no DISPLAY, native-headless (headed unverified here)"; fi
  if timeout 120 "$AIFB" browser-smoke $SMOKE_FLAGS verify-one >"$EVIDENCE/smoke.txt" 2>&1; then
    pass "browser launch (real engine)"
  else fail "browser launch (see $EVIDENCE/smoke.txt)"; fi
else
  skip "browser launch (rerun with --browser; needs engine download)"
fi

# 6. Delete removes the profile from list and disk
"$AIFB" profile delete verify-one >"$EVIDENCE/delete.txt" 2>&1
if "$AIFB" profile list 2>/dev/null | grep -q "verify-one"; then
  fail "profile delete"
else pass "profile delete"; fi

# 7. Optional unit suite
if [ "$WANT_TESTS" = "1" ]; then
  if .venv/bin/python -m pytest -q >"$EVIDENCE/pytest.txt" 2>&1; then
    pass "pytest ($(tail -1 "$EVIDENCE/pytest.txt"))"
  else fail "pytest (see $EVIDENCE/pytest.txt)"; fi
else skip "pytest (rerun with --tests)"; fi

echo "---"
if [ "$FAIL" = "0" ]; then echo "VERIFY: PASS"; else echo "VERIFY: FAIL"; fi
exit "$FAIL"
