#!/bin/bash
# Final verification for the 2026-12-14 evidence package. Every step writes an exit code to STATUS.
# The running game (API on 5970, PID 1791057, Api/bin) is NOT rebuilt: builds go to $W/bin.
P="/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/projects/p5"
SRC="$P/source"
W="$P/work/e2e-20261214/regress"
EV="$SRC/evidence/mansion-only/final-verification-20261214"
STATUS="$EV/status.txt"
API_PORT=5960
mkdir -p "$W" "$EV" || exit 1
: > "$STATUS"
log() { echo "$(date -Iseconds) $1" | tee -a "$STATUS"; }
cd "$SRC" || exit 1
log "START source HEAD=$(git rev-parse --short HEAD) branch=$(git branch --show-current) main=$(git rev-parse --short main)"

# 1. Release builds into separate output folders (running game's Api/bin untouched)
for proj in Rules/Rules.csproj Api/Api.csproj Tests.Mansion/Tests.Mansion.csproj Rules.Mansion.Tests/Rules.Mansion.Tests.csproj; do
  name=$(basename "$proj" .csproj)
  dotnet build "$proj" -c Release -o "$W/bin/$name" --nologo > "$EV/build-$name.log" 2>&1
  rc=$?
  log "build $name exit=$rc warnings=$(grep -c ' warning ' "$EV/build-$name.log") errors=$(grep -c ' error ' "$EV/build-$name.log")"
done

# 2. Fresh scratch database and API (separate from the running game)
(cd "$SRC/Api" && env STORE=sqlite GAME_DB="$W/regress.db" dotnet "$W/bin/Api/Api.dll" --migrate > "$EV/migrate.log" 2>&1)
log "migrate scratch DB exit=$?"
(cd "$SRC/Api" && env STORE=sqlite GAME_DB="$W/regress.db" TRAINING_FAILURES=1 HINT_URL=http://127.0.0.1:5056 dotnet "$W/bin/Api/Api.dll" --urls http://127.0.0.1:$API_PORT > "$EV/api-under-test.log" 2>&1 & echo $! > "$W/api.pid")
sleep 8
log "test API pid=$(cat "$W/api.pid") port=$API_PORT page=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$API_PORT/) hint=$(curl -s http://127.0.0.1:5056/healthz)"

# 3. Unit and rules tests (includes generator tests G1-G9)
dotnet test Rules.Mansion.Tests/Rules.Mansion.Tests.csproj -c Release --nologo > "$EV/rules-tests.log" 2>&1
log "rules + generator tests exit=$? $(grep -E 'Passed!|Failed!' "$EV/rules-tests.log" | tail -1)"

# 4. Hint service tests
(cd hint-server && npm test > "$EV/hint-service-tests.log" 2>&1)
log "hint-service npm test exit=$? $(grep -E '^# (pass|fail)' "$EV/hint-service-tests.log" | tr '\n' ' ')"

# 5. HTTP suite (H1-H24, J7)
BASE_URL=http://127.0.0.1:$API_PORT TRAINING_FAILURES=1 dotnet run --project Tests.Mansion -c Release > "$EV/http-suite.log" 2>&1
log "HTTP Tests.Mansion exit=$? $(grep -E '^PASS [0-9]+' "$EV/http-suite.log" | tr -s ' ')"

# 6. Independent API and rules verifier (25 chained boards, random walks, rules, errors)
(cd "$P/work/e2e-20261213" && timeout 900 python3 verify_api.py http://127.0.0.1:$API_PORT "$EV/api-verifier.json" > "$EV/api-verifier.log" 2>&1)
log "independent API verifier exit=$? $(tail -1 "$EV/api-verifier.log")"

# 7. Browser suites with real clicks
(cd "$P/work/e2e-20261213" && timeout 900 node verify_browser.mjs http://127.0.0.1:$API_PORT "$EV/browser-verifier.json" > "$EV/browser-verifier.log" 2>&1)
log "browser verifier (real clicks) exit=$? $(grep -E '^(PASS|FAIL)' "$EV/browser-verifier.log" | awk '{print $1}' | sort | uniq -c | tr -s ' ' | tr '\n' ' ')"
(cd checks/browser && timeout 600 node mansion.mjs http://127.0.0.1:$API_PORT success > "$EV/browser-suite.log" 2>&1)
log "browser mansion.mjs success exit=$? $(grep -E '^PASS [0-9]+' "$EV/browser-suite.log" | tr -s ' ')"

# 8. Rehearsal in three hint modes (own workspaces)
for mode in success validation timeout; do
  python3 checks/mansion_rehearse.py --hint-mode "$mode" --workspace "$W/rehearsal-$mode" > "$EV/rehearsal-$mode.log" 2>&1
  log "rehearsal $mode exit=$?"
done

# 9. Compatibility, retired, hint failure/contract, schema, restart, telemetry
python3 checks/mansion_legacy_row_check.py --source "$SRC" --workspace "$W/legacy" > "$EV/legacy-row.log" 2>&1; log "legacy-row exit=$? $(grep -E '^PASS|^FAIL' "$EV/legacy-row.log" | tail -1)"
python3 checks/mansion_retired_row_check.py --source "$SRC" --workspace "$W/retired" > "$EV/retired-row.log" 2>&1; log "retired-row exit=$? $(grep -E '^PASS|^FAIL' "$EV/retired-row.log" | tail -1)"
python3 checks/mansion_hint_failure_check.py --source "$SRC" --workspace "$W/j4j5" > "$EV/hint-failure.log" 2>&1; log "hint-failure J4/J5 exit=$? $(grep -E '^PASS|^FAIL' "$EV/hint-failure.log" | tail -1)"
(cd checks && python3 mansion_hint_contract_check.py --source "$SRC" --workspace "$W/j6" > "$EV/hint-contract.log" 2>&1); log "hint-contract J6 exit=$? $(grep -E '^PASS|^FAIL' "$EV/hint-contract.log" | tail -1)"
python3 checks/mansion_schema_check.py --source "$SRC" --workspace "$W/p4" > "$EV/schema.log" 2>&1; log "schema P4 exit=$? $(grep -E '^PASS|^FAIL' "$EV/schema.log" | tail -1)"
python3 checks/mansion_restart_check.py --source "$SRC" --workspace "$W/r6" --port 5072 > "$EV/restart.log" 2>&1; log "restart R6 exit=$? $(grep -E '^PASS|^FAIL' "$EV/restart.log" | tail -1)"
python3 checks/mansion_telemetry.py --workspace "$W/r5" > "$EV/telemetry-r5.log" 2>&1; log "telemetry R5 (own pod, source) exit=$? $(grep -E '^PASS|^FAIL' "$EV/telemetry-r5.log" | tail -1)"

# 10. Stop only the test API started by this script (PID from api.pid)
PID=$(ss -ltnp | grep ":$API_PORT " | grep -oE 'pid=[0-9]+' | head -1 | cut -d= -f2)
if [ -n "$PID" ] && tr '\0' ' ' < /proc/$PID/cmdline | grep -q "$W/bin/Api/Api.dll"; then
  kill "$PID"; sleep 2; log "test API stopped (listener pid $PID, verified by command line)"
else
  log "test API not stopped: listener on $API_PORT was not verified as this run's (pid='$PID')"
fi
log "running game on 5970 untouched by this script"
log DONE
