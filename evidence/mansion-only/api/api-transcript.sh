#!/usr/bin/env bash
# Records real Mansion API requests and responses (status line, headers and body) against a running API.
# Usage: api-transcript.sh <baseUrl> > api-transcript.txt
# Every response below is what the server returned in this run. Nothing is edited.
set -u
BASE="${1:?usage: api-transcript.sh <baseUrl>}"

show() {  # show <label> <curl args...>
  echo "=== $1"
  shift
  echo "\$ curl -s -i $*"
  curl -s -i "$@" | tr -d '\r'
  echo
  echo
}

json_id() { python3 -c 'import json,sys;print(json.load(sys.stdin)["sessionId"])'; }

echo "# Haunted Mansion API transcript"
echo "# base: $BASE"
echo "# date: $(date -Iseconds)"
echo

show "1. Create a Mansion session" -X POST "$BASE/api/sessions" -H 'Content-Type: application/json' -d '{"boardId":"mansion-5x5"}'
SID=$(curl -s -X POST "$BASE/api/sessions" -H 'Content-Type: application/json' -d '{"boardId":"mansion-5x5"}' | json_id)
echo "# sessionId used below: $SID"
echo

show "2. Retrieve the session" "$BASE/api/sessions/$SID"

show "3. Valid move (east)" -X POST "$BASE/api/sessions/$SID/actions" -H 'Content-Type: application/json' -d '{"type":"move","direction":"east"}'

show "4. Invalid move (south from (1,4): off the bottom edge of the board)" -X POST "$BASE/api/sessions/$SID/actions" -H 'Content-Type: application/json' -d '{"type":"move","direction":"south"}'

show "5. Malformed request body (unknown action type)" -X POST "$BASE/api/sessions/$SID/actions" -H 'Content-Type: application/json' -d '{"type":"jump","direction":"east"}'

show "6. Hint request (game state unchanged)" -X POST "$BASE/api/sessions/$SID/hint" -H 'Content-Type: application/json' -d '{}'

show "7. Session after the hint (position and moves unchanged from step 3)" "$BASE/api/sessions/$SID"

# Locked door in its own session: E, N, E (ghost A), E, N, N to (3,1), then N into the locked door.
DID=$(curl -s -X POST "$BASE/api/sessions" -H 'Content-Type: application/json' -d '{"boardId":"mansion-5x5"}' | json_id)
for d in east north east east north north; do
  curl -s -o /dev/null -X POST "$BASE/api/sessions/$DID/actions" -H 'Content-Type: application/json' -d "{\"type\":\"move\",\"direction\":\"$d\"}"
done
show "8. Locked door without the key (second session, state after six moves)" -X POST "$BASE/api/sessions/$DID/actions" -H 'Content-Type: application/json' -d '{"type":"move","direction":"north"}'

show "9. Unknown session id" "$BASE/api/sessions/no-such-session"

show "10. Retired board id (reference): board document" "$BASE/api/boards/reference"

show "11. Retired board id (reference): create session" -X POST "$BASE/api/sessions" -H 'Content-Type: application/json' -d '{"boardId":"reference"}'

show "12. Current board document (mansion-5x5)" "$BASE/api/boards/mansion-5x5"
