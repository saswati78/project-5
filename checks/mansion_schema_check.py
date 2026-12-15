#!/usr/bin/env python3
"""P5/Mansion P4: the database schema is unchanged and both boards store their sessions in it.

    python3 checks/mansion_schema_check.py --source SRC --workspace NEW_DIR [--base main]

1. Migrations: the Api/Migrations files in SRC are byte-identical to the BASE branch (git, read-only), so no
   new migration was introduced. The blob hashes of every migration file are recorded.
2. Build SRC in a copy, run `--migrate` on a NEW SQLite database, then start the API on that database.
3. Create one "mansion-5x5" session and play one move in it. (The retired reference board is not created.)
4. Read the schema with sqlite3 (read-only URI): the table list, the Sessions columns and types, the primary key,
   the __EFMigrationsHistory rows, and the stored rows (BoardId, StateJson keys).
Expected: Sessions has exactly SessionId, BoardId, StateJson (TEXT, NOT NULL), SessionId is the primary key, one
migration (InitialSessions), and the row's BoardId matches its session. Writes NEW_DIR/schema-evidence.json.
Exit 0 only when every check passes. The workspace must be new. The retained database is never opened.
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)
PACKAGE = os.path.normpath(os.path.join(SOURCE, "..", "..", "..", "assets", "integrated-release"))
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402  (supplied, unchanged)

MIGRATIONS = "Api/Migrations"
EXPECTED_COLUMNS = {"SessionId": "TEXT", "BoardId": "TEXT", "StateJson": "TEXT"}
EXPECTED_MIGRATIONS = ["20261010222958_InitialSessions"]


def git(path, *args):
    return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def migration_blobs(path, ref):
    out = git(path, "ls-tree", "-r", ref, "--", MIGRATIONS).stdout
    blobs = {}
    for line in out.splitlines():
        meta, name = line.split("\t", 1)
        blobs[name] = meta.split()[2]
    return blobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=SOURCE)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--base", default="main")
    args = ap.parse_args()
    ws = w.new_workspace(args.workspace)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    env = dict(os.environ, STORE="sqlite", GAME_DB=db, TRAINING_FAILURES="1", LAB_ENV="local-rehearsal")

    results = []
    evidence = {"workspace": ws, "source": src, "head": git(src, "rev-parse", "HEAD").stdout.strip(),
                "base": args.base, "baseCommit": git(src, "rev-parse", args.base).stdout.strip()}

    def check(label, ok):
        results.append((label, bool(ok)))

    # 1. Migrations versus the base branch (read-only git).
    head_blobs = migration_blobs(src, "HEAD")
    base_blobs = migration_blobs(src, args.base)
    evidence["migrationBlobs"] = {"head": head_blobs, "base": base_blobs}
    check("migrations: same files on HEAD and base", sorted(head_blobs) == sorted(base_blobs))
    check("migrations: blob hashes identical to base (no new or changed migration)", head_blobs == base_blobs and head_blobs)
    diff = git(src, "diff", "--name-status", args.base, "HEAD", "--", MIGRATIONS).stdout.strip()
    evidence["migrationDiffVsBase"] = diff
    check("migrations: git diff vs base is empty", diff == "")

    # 2-3. Build, migrate a new database, run the API, create one session per board and play one move.
    build_dir = w.short_build_dir()
    w.copy_source(src, build_dir)
    w.build(build_dir, os.path.join(ws, "build.log"))
    w.run(["dotnet", w.api_dll(build_dir), "--migrate"], cwd=os.path.join(build_dir, "Api"), env=env,
          log=os.path.join(ws, "migrate.log"))
    base_url = None
    created = {}
    with w.Processes() as procs:
        port = w.free_port()
        base_url = f"http://127.0.0.1:{port}"
        proc = procs.start("api", ["dotnet", w.api_dll(build_dir), "--urls", base_url],
                           cwd=os.path.join(build_dir, "Api"), env=env, log_path=os.path.join(ws, "api.log"))
        if not w.wait_ready(base_url + "/health", 90, proc):
            w.fail("API did not start")
        for board in ("mansion-5x5",):
            _, _, session = w.http("POST", base_url + "/api/sessions", {"boardId": board, "layout": "classic"})
            sid = session["sessionId"]
            status, _, moved = w.http("POST", f"{base_url}/api/sessions/{sid}/actions",
                                      {"type": "move", "direction": "east"})
            created[board] = {"sessionId": sid, "moveEastStatus": status}
            check(f"{board}: a move east is accepted through the API (HTTP {status})", status == 200)
    # The API has stopped (the Processes context has exited). Read the database directly, read-only.

    # 4. Schema and rows.
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        columns = {r[1]: (r[2], bool(r[3]), bool(r[5])) for r in con.execute('PRAGMA table_info("Sessions")')}
        evidence["tables"] = tables
        evidence["sessionsColumns"] = {k: {"type": v[0], "notNull": v[1], "primaryKey": v[2]} for k, v in columns.items()}
        history = [r[0] for r in con.execute('SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY "MigrationId"')]
        evidence["migrationHistory"] = history
        rows = []
        for session_id, board_id, state_json in con.execute('SELECT "SessionId","BoardId","StateJson" FROM "Sessions"'):
            stored = json.loads(state_json)
            # Rows written since per-session boards hold { "board": ..., "state": ... }; older rows hold the state itself.
            state = stored["state"] if isinstance(stored, dict) and "state" in stored else stored
            rows.append({"sessionId": session_id, "boardId": board_id,
                         "stateKeys": sorted(state.keys()) if isinstance(state, dict) else None,
                         "hasKeyField": isinstance(state, dict) and "hasKey" in state,
                         "storedFormat": "board+state" if state is not stored else "state-only"})
        evidence["rows"] = rows
    finally:
        con.close()

    # __EFMigrationsLock is the lock table EF Core 10 creates for migrations on SQLite; it is not application data.
    check("tables: Sessions plus the EF Core migration tables only",
          sorted(tables) == ["Sessions", "__EFMigrationsHistory", "__EFMigrationsLock"])
    check("Sessions columns are exactly SessionId, BoardId, StateJson (TEXT, NOT NULL)",
          {k: v[0] for k, v in columns.items()} == EXPECTED_COLUMNS and all(v[1] for v in columns.values()))
    check("SessionId is the primary key", columns.get("SessionId", (None, None, False))[2] is True
          and sum(1 for v in columns.values() if v[2]) == 1)
    check("migration history is exactly InitialSessions", history == EXPECTED_MIGRATIONS)
    by_board = {r["boardId"]: r for r in rows}
    check("one row, for mansion-5x5", len(rows) == 1 and set(by_board) == {"mansion-5x5"})
    check("mansion row stores hasKey in StateJson (the Mansion fields use the same column)",
          "mansion-5x5" in by_board and by_board["mansion-5x5"]["hasKeyField"] is True)
    for board in ("mansion-5x5",):
        check(f"{board}: stored row sessionId matches the API session",
              board in by_board and by_board[board]["sessionId"] == created.get(board, {}).get("sessionId"))
    evidence["createdSessions"] = created

    for label, ok in results:
        w.say(f"  {'ok  ' if ok else 'FAIL'} {label}")
    passed = all(ok for _, ok in results)
    evidence["checks"] = {label: ok for label, ok in results}
    evidence["passed"] = passed
    w.write_json(os.path.join(ws, "schema-evidence.json"), evidence)
    w.say(f"{'PASS' if passed else 'FAIL'} mansion schema checks ({sum(ok for _, ok in results)}/{len(results)}) workspace {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
