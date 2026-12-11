#!/usr/bin/env python3
"""P1: a reference session written by the ORIGINAL main code is read and continued by the new code.

    python3 legacy_row_check.py --source SRC --workspace NEW_DIR

1. Export the `main` branch of SRC (git archive, no checkout, no change to the repository).
2. Build and run the main API on a new SQLite database: create a reference session and play East.
   Record the envelope it returns. Stop it.
3. Build and run the CURRENT API on the SAME database file: GET the session.
   It must return the same envelope, and the reference state must not gain mansion fields.
4. Play West on the restored session with the current API: accepted, one move charged, and the stored
   JSON still has only the original reference fields.
Exit 0 only when every check passes. The workspace must be new.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True
PACKAGE = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402

REFERENCE_STATE_KEYS = {"position", "movesRemaining", "score", "collected", "status"}
MANSION_FIELDS = ("hasKey", "doorOpen", "ghostsEncountered")


def export_main(src, dest):
    data = subprocess.run(["git", "-C", src, "archive", "main"], check=True, capture_output=True).stdout
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest)


def build_and_run(label, source_dir, ws, db, port_hint=None):
    build_dir = w.short_build_dir()
    w.copy_source(source_dir, build_dir)
    w.build(build_dir, os.path.join(ws, f"{label}-build.log"))
    env = dict(os.environ, STORE="sqlite", GAME_DB=db)
    w.run(["dotnet", w.api_dll(build_dir), "--migrate"], cwd=os.path.join(build_dir, "Api"), env=env,
          log=os.path.join(ws, f"{label}-migrate.log"))
    return build_dir, env


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    args = ap.parse_args()
    ws = w.new_workspace(args.workspace)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    main_src = os.path.join(ws, "main-src")
    export_main(src, main_src)
    results = []

    # Step 2: the original main code writes the row.
    build_main, env_main = build_and_run("main", main_src, ws, db)
    port = w.free_port()
    base = f"http://127.0.0.1:{port}"
    with w.Processes() as procs:
        api = procs.start("api-main", ["dotnet", w.api_dll(build_main), "--urls", base],
                          cwd=os.path.join(build_main, "Api"), env=env_main, log_path=os.path.join(ws, "api-main.log"))
        if not w.wait_ready(base + "/health", 90, api):
            w.fail("main API did not start")
        _, _, created = w.http("POST", base + "/api/sessions", {"boardId": "reference"})
        sid = created["sessionId"]
        _, _, written = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "east"})
    results.append(("main wrote the reference session (East accepted)", isinstance(written, dict) and "state" in written))
    results.append(("main's stored state has exactly the five reference fields",
                    set(written["state"].keys()) == REFERENCE_STATE_KEYS))

    # Step 3: the current code reads the same database file.
    build_new, env_new = build_and_run("new", src, ws, db)
    port = w.free_port()
    base = f"http://127.0.0.1:{port}"
    with w.Processes() as procs:
        api = procs.start("api-new", ["dotnet", w.api_dll(build_new), "--urls", base],
                          cwd=os.path.join(build_new, "Api"), env=env_new, log_path=os.path.join(ws, "api-new.log"))
        if not w.wait_ready(base + "/health", 90, api):
            w.fail("current API did not start")
        status, _, read = w.http("GET", f"{base}/api/sessions/{sid}")
        results.append(("current API reads the legacy row: 200", status == 200))
        results.append(("the envelope read by the current API equals the one main wrote", read == written))
        results.append(("the reference state gains no mansion fields",
                        isinstance(read, dict) and not any(f in read["state"] for f in MANSION_FIELDS)))

        # Step 4: continue the legacy game with the current code.
        status, _, moved = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "west"})
        results.append(("West on the legacy session is accepted (200)", status == 200))
        results.append(("West costs exactly one move (6 -> 5 -> 4)",
                        status == 200 and moved["state"]["movesRemaining"] == 4))
        results.append(("the reference state keeps only the five original fields after the move",
                        status == 200 and set(moved["state"].keys()) == REFERENCE_STATE_KEYS))

    import sqlite3
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        (state_json,) = con.execute("SELECT StateJson FROM Sessions WHERE SessionId = ?", (sid,)).fetchone()
    finally:
        con.close()
    results.append(("the stored JSON for the reference session has no mansion fields",
                    not any(f in state_json for f in MANSION_FIELDS)))

    evidence = {"sessionId": sid, "writtenByMain": written, "readByCurrent": read, "afterWest": moved,
                "storedStateJson": state_json}
    with open(os.path.join(ws, "legacy-row-evidence.json"), "w", encoding="utf-8") as f:
        json.dump(evidence, f, indent=2)
    for label, ok in results:
        w.say(f"  {'ok  ' if ok else 'FAIL'} {label}")
    passed = all(ok for _, ok in results)
    w.say(f"{'PASS' if passed else 'FAIL'} P1 legacy-row check ({sum(ok for _, ok in results)}/{len(results)}) workspace {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
