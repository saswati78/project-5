#!/usr/bin/env python3
"""Haunted Mansion: stored sessions of the retired 3x3 board are refused explicitly and never changed.

    python3 checks/mansion_retired_row_check.py --source SRC --workspace NEW_DIR

Replaces the former P1 legacy-reference check (the reference game is no longer part of this release).
1. Build SRC in a copy and run --migrate on a NEW SQLite database.
2. Insert one row with BoardId "reference" and a reference-shaped StateJson, directly into the new database.
   Its raw bytes are recorded before any request.
3. Start the API on that database and check:
   - GET the row -> 410 BOARD_RETIRED with a requestId
   - POST an action on the row -> 410 BOARD_RETIRED, and the row is unchanged
   - POST a hint for the row -> 410 BOARD_RETIRED, and the row is unchanged
   - GET /api/boards/reference -> 404 (no reference board is served)
   - POST /api/sessions with boardId "reference" -> 404 (no new reference session can be created)
   - a new mansion-5x5 session is created and played (200): the same database still serves Mansion
4. Read the row again directly from SQLite: it must be byte-for-byte the same as before.
Writes NEW_DIR/retired-row-evidence.json. Exit 0 only when every check passes. The workspace must be new.
The retained database is never opened.
"""
import argparse
import json
import os
import sqlite3
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)
PACKAGE = os.path.normpath(os.path.join(SOURCE, "..", "..", "..", "assets", "integrated-release"))
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402  (supplied, unchanged)

LEGACY_ID = "legacy-reference-0001"
LEGACY_STATE = '{"position":{"x":1,"y":0},"movesRemaining":5,"score":0,"collected":[],"status":"playing"}'


def read_row(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return con.execute('SELECT "SessionId","BoardId","StateJson" FROM "Sessions" WHERE "SessionId"=?',
                           (LEGACY_ID,)).fetchall()
    finally:
        con.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=SOURCE)
    ap.add_argument("--workspace", required=True)
    args = ap.parse_args()
    ws = w.new_workspace(args.workspace)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    env = dict(os.environ, STORE="sqlite", GAME_DB=db, TRAINING_FAILURES="1", LAB_ENV="local-rehearsal")

    build_dir = w.short_build_dir()
    w.copy_source(src, build_dir)
    w.build(build_dir, os.path.join(ws, "build.log"))
    w.run(["dotnet", w.api_dll(build_dir), "--migrate"], cwd=os.path.join(build_dir, "Api"), env=env,
          log=os.path.join(ws, "migrate.log"))

    con = sqlite3.connect(db)
    con.execute('INSERT INTO "Sessions" ("SessionId","BoardId","StateJson") VALUES (?,?,?)',
                (LEGACY_ID, "reference", LEGACY_STATE))
    con.commit()
    con.close()
    before = read_row(db)

    results = []
    evidence = {"workspace": ws, "source": src, "legacyRowBefore": before[0] if before else None}

    def check(label, ok):
        results.append((label, bool(ok)))

    check("setup: the legacy row is stored", len(before) == 1)
    with w.Processes() as procs:
        port = w.free_port()
        base = f"http://127.0.0.1:{port}"
        proc = procs.start("api", ["dotnet", w.api_dll(build_dir), "--urls", base],
                           cwd=os.path.join(build_dir, "Api"), env=env, log_path=os.path.join(ws, "api.log"))
        if not w.wait_ready(base + "/health", 90, proc):
            w.fail("API did not start")

        status, _, body = w.http("GET", f"{base}/api/sessions/{LEGACY_ID}")
        evidence["getLegacy"] = {"httpStatus": status, "body": body}
        check("GET legacy row -> 410", status == 410)
        check("GET legacy row -> code BOARD_RETIRED with requestId",
              isinstance(body, dict) and body.get("code") == "BOARD_RETIRED" and bool(body.get("requestId")))

        status, _, body = w.http("POST", f"{base}/api/sessions/{LEGACY_ID}/actions", {"type": "move", "direction": "east"})
        evidence["actionLegacy"] = {"httpStatus": status, "code": body.get("code") if isinstance(body, dict) else None}
        check("POST action on legacy row -> 410 BOARD_RETIRED",
              status == 410 and isinstance(body, dict) and body.get("code") == "BOARD_RETIRED")

        status, _, body = w.http("POST", f"{base}/api/sessions/{LEGACY_ID}/hint", {})
        evidence["hintLegacy"] = {"httpStatus": status, "code": body.get("code") if isinstance(body, dict) else None}
        check("POST hint on legacy row -> 410 BOARD_RETIRED",
              status == 410 and isinstance(body, dict) and body.get("code") == "BOARD_RETIRED")

        status, _, _ = w.http("GET", f"{base}/api/boards/reference")
        check("GET /api/boards/reference -> 404", status == 404)

        status, _, body = w.http("POST", f"{base}/api/sessions", {"boardId": "reference"})
        check("POST /api/sessions boardId reference -> 404 NOT_FOUND",
              status == 404 and isinstance(body, dict) and body.get("code") == "NOT_FOUND")

        status, _, created = w.http("POST", f"{base}/api/sessions", {"boardId": "mansion-5x5"})
        check("POST /api/sessions boardId mansion-5x5 -> 201-style envelope", status == 201 and "sessionId" in created)
        sid = created["sessionId"]
        # A retired row named as the previous game is ignored: the new Mansion game is still created.
        status, _, _ = w.http("POST", f"{base}/api/sessions",
                              {"boardId": "mansion-5x5", "previousSessionId": LEGACY_ID})
        evidence["newGameWithRetiredPrevious"] = {"httpStatus": status}
        check("a new Mansion game naming a retired row as previousSessionId -> 201", status == 201)
        status, _, moved = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "east"})
        check("the same database still plays Mansion (east accepted)", status == 200)

    after = read_row(db)
    evidence["legacyRowAfter"] = after[0] if after else None
    check("legacy row unchanged after every request (raw bytes equal)", after == before)

    for label, ok in results:
        w.say(f"  {'ok  ' if ok else 'FAIL'} {label}")
    passed = all(ok for _, ok in results)
    evidence["checks"] = {label: ok for label, ok in results}
    evidence["passed"] = passed
    w.write_json(os.path.join(ws, "retired-row-evidence.json"), evidence)
    w.say(f"{'PASS' if passed else 'FAIL'} mansion retired-row checks ({sum(ok for _, ok in results)}/{len(results)}) workspace {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
