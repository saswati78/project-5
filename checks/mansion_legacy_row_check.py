#!/usr/bin/env python3
"""Haunted Mansion: a session stored before per-session boards still loads, on the classic board.

    python3 checks/mansion_legacy_row_check.py --source SRC --workspace NEW_DIR

Rows written before this change hold the bare game state in StateJson (no board). They must keep working.
1. Build the API from SRC and run --migrate on a NEW SQLite database inside NEW_DIR.
2. Insert one legacy row directly: BoardId "mansion-5x5", StateJson = the bare state after E, N (position (1,3),
   24 moves). This is the old row shape.
3. Start the API on that database and check:
   - GET the legacy row -> 200; its board equals the classic reference board; its state equals the stored state
   - POST a move north -> 200 (legal on the classic board: (1,2)); moves left 23
   - the row is now saved in the new format: a JSON object with "board" and "state"
   - a new generated game still works on the same database
Writes NEW_DIR/legacy-row-evidence.json. Exit 0 only when every check passes. The workspace must be new.
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

LEGACY_STATE = {
    "position": {"x": 1, "y": 3}, "movesRemaining": 24, "score": 0, "collected": [],
    "status": "playing", "hasKey": False, "doorOpen": False, "ghostsEncountered": [],
}
LEGACY_ID = "legacy-row-" + os.urandom(4).hex()


def free_port():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http(method, url, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    args = ap.parse_args()

    ws = os.path.abspath(args.workspace)
    if os.path.exists(ws):
        sys.exit(f"workspace must be new: {ws}")
    os.makedirs(ws)
    api_dir = os.path.join(os.path.abspath(args.source), "Api")
    dll = os.path.join(api_dir, "bin", "Release", "net10.0", "Api.dll")
    db = os.path.join(ws, "game.db")
    env = dict(os.environ, STORE="sqlite", GAME_DB=db, LAB_ENV="legacy-row-check", TRAINING_FAILURES="0",
               HINT_URL="http://127.0.0.1:9")
    log = open(os.path.join(ws, "api.log"), "w", encoding="utf-8")

    results = []

    def check(label, ok):
        results.append({"check": label, "ok": bool(ok)})
        print(f"  {'ok  ' if ok else 'FAIL'} {label}")

    subprocess.run(["dotnet", dll, "--migrate"], env=env, cwd=api_dir, check=True, stdout=subprocess.DEVNULL)

    con = sqlite3.connect(db)
    con.execute('INSERT INTO "Sessions" ("SessionId","BoardId","StateJson") VALUES (?,?,?)',
                (LEGACY_ID, "mansion-5x5", json.dumps(LEGACY_STATE)))
    con.commit()
    con.close()

    port = free_port()
    base = f"http://127.0.0.1:{port}"
    api = subprocess.Popen(["dotnet", dll, "--urls", base], env=env, cwd=api_dir, stdout=log, stderr=log)
    try:
        for _ in range(120):
            time.sleep(0.5)
            try:
                if http("GET", base + "/health")[0] == 200:
                    break
            except Exception:
                pass

        status, legacy = http("GET", f"{base}/api/sessions/{LEGACY_ID}")
        check("GET legacy row -> 200", status == 200)
        check("legacy row keeps its state", legacy["state"] == LEGACY_STATE)
        _, reference = http("GET", f"{base}/api/boards/mansion-5x5")
        check("legacy row is played on the classic board", legacy["board"] == reference)

        status, moved = http("POST", f"{base}/api/sessions/{LEGACY_ID}/actions", {"type": "move", "direction": "north"})
        check("north from (1,3) on the legacy row -> 200", status == 200)
        check("moves left after the move is 23", status == 200 and moved["state"]["movesRemaining"] == 23)
        check("the legacy row keeps the classic board after the move", status == 200 and moved["board"] == reference)

        con = sqlite3.connect(db)
        raw = json.loads(con.execute('SELECT "StateJson" FROM "Sessions" WHERE "SessionId"=?', (LEGACY_ID,)).fetchone()[0])
        con.close()
        check("the saved row is in the new format (board and state)", isinstance(raw, dict) and "board" in raw and "state" in raw)

        status, generated = http("POST", f"{base}/api/sessions", {"boardId": "mansion-5x5"})
        check("a new generated game on the same database -> 201", status == 201)
        check("the new game has its own board, not the classic one", generated["board"] != reference)
    finally:
        api.terminate()
        api.wait(timeout=20)
        log.close()

    ok = all(r["ok"] for r in results)
    with open(os.path.join(ws, "legacy-row-evidence.json"), "w", encoding="utf-8") as f:
        json.dump({"legacyRowId": LEGACY_ID, "checks": results, "pass": ok}, f, indent=2)
    print(f"\nPASS {sum(r['ok'] for r in results)}  FAIL {sum(not r['ok'] for r in results)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
