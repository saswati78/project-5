#!/usr/bin/env python3
"""Mansion R6: a Haunted Mansion session survives a real application restart.

    python3 mansion_restart_check.py --source SRC --workspace NEW_DIR [--port 5072]

Uses the same helpers as restart_check.py (run.py serve, SIGTERM, a retained SQLite database).
1. Start `run.py serve` on NEW_DIR and create a mansion session.
2. Play E, E (key), W, N, E (Ghost A, penalty applied): hasKey, a recorded ghost and a non-zero move count.
3. Record the full envelope, stop serve with SIGTERM and confirm the port is closed.
4. Start serve again on the SAME workspace (new process, same database file).
5. GET the session: the whole envelope must equal the one recorded before the stop.
6. Play W on the restored session: it must be accepted and cost one move from the restored count.
7. The original session is unaffected by a new game.
Writes mansion-restart-evidence.json in NEW_DIR. Exit 0 only when every check passes.
"""
import argparse
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
PACKAGE = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
RUN = os.path.join(PACKAGE, "run.py")


def http(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    except OSError:
        return 0, None  # not listening yet
    try:
        return status, json.loads(text) if text else None
    except json.JSONDecodeError:
        return status, text  # /health answers with plain text


def wait_for(predicate, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.5)
    return False


def port_open(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_serve(src, ws, port, log_name):
    log = open(os.path.join(ws, log_name), "w", encoding="utf-8")
    proc = subprocess.Popen(["python3", RUN, "serve", "--source", src, "--workspace", ws,
                             "--hint-mode", "success", "--port", str(port)],
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    base = f"http://127.0.0.1:{port}"
    ready = wait_for(lambda: proc.poll() is None and port_open(port) and http("GET", base + "/health")[0] == 200, 300)
    if not ready:
        proc.kill()
        raise SystemExit(f"FAIL serve did not become ready (see {ws}/{log_name})")
    return proc, base, log


def stop_serve(proc, port):
    proc.send_signal(signal.SIGTERM)
    try:
        proc.wait(timeout=120)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    return (not port_open(port)) and proc.returncode is not None


def db_row(db_path, session_id):
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        table = next(t for t in tables if t.lower().startswith("session"))
        cols = [c[1] for c in con.execute(f"PRAGMA table_info({table})")]
        rows = con.execute(f"SELECT * FROM {table}").fetchall()
        count = len(rows)
        mine = [dict(zip(cols, r)) for r in rows if session_id in [str(v) for v in r]]
        return {"tables": tables, "table": table, "columns": cols, "rowCount": count,
                "rowForSession": {k: (str(v)[:200] if v is not None else None) for k, v in mine[0].items()} if mine else None}
    finally:
        con.close()


ROUTE = ["east", "east", "west", "north", "east"]  # key, back to (1,4), (1,3), Ghost A at (2,3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--port", type=int, default=5072)
    args = ap.parse_args()
    ws = os.path.abspath(args.workspace)
    if os.path.exists(ws) and os.listdir(ws):
        raise SystemExit(f"FAIL {ws} exists and is not empty")
    os.makedirs(ws)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    checks, evidence = {}, {"workspace": ws, "port": args.port, "route": ROUTE}

    # Run 1: create, play to a state with a key and a ghost, record the envelope.
    proc1, base, _ = start_serve(src, ws, args.port, "serve-run1.log")
    _, created = http("POST", base + "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
    sid = created["sessionId"]
    last = None
    for direction in ROUTE:
        status, last = http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": direction})
        checks[f"run 1: move {direction} returns 200"] = status == 200
    _, before = http("GET", f"{base}/api/sessions/{sid}")
    st = before["state"]
    checks["run 1: state before stop has the key, one ghost and 19 moves left"] = (
        st["hasKey"] is True and st["ghostsEncountered"] == ["ghost-a"] and st["movesRemaining"] == 19
        and st["position"] == {"x": 2, "y": 3})
    checks["run 1: the move response equals the stored envelope"] = last == before
    evidence.update(sessionId=sid, before=before)
    checks["run 1: stopping serve (SIGTERM) closes the port"] = stop_serve(proc1, args.port)
    evidence["dbRowAfterRun1"] = db_row(db, sid)
    checks["run 1: the database row carries the mansion board id"] = (
        (evidence["dbRowAfterRun1"]["rowForSession"] or {}).get("BoardId") == "mansion-5x5")

    # Run 2: same command, same workspace, same database file, new process.
    proc2, base, _ = start_serve(src, ws, args.port, "serve-run2.log")
    checks["run 2: a new serve process was started"] = proc2.pid != proc1.pid
    status, after = http("GET", f"{base}/api/sessions/{sid}")
    evidence.update(afterRestartStatus=status, after=after)
    checks["restart: GET of the original session returns 200"] = status == 200
    checks["restart: the whole envelope equals the envelope before the stop"] = after == before
    checks["restart: hasKey, doorOpen, ghostsEncountered and score are equal"] = all(
        after["state"][f] == before["state"][f] for f in ("hasKey", "doorOpen", "ghostsEncountered", "score"))

    # The restored state drives the rules: a west step costs exactly one move from the restored count.
    status, moved = http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "west"})
    checks["restart: a move on the restored session returns 200"] = status == 200
    checks["restart: that move costs one move from the restored count (19 -> 18)"] = (
        status == 200 and moved["state"]["movesRemaining"] == 18 and moved["state"]["position"] == {"x": 1, "y": 3})
    evidence["afterMove"] = moved

    # New game is not a reset: a new session is created and the original stays as it was.
    _, newer = http("POST", base + "/api/sessions", {"boardId": "mansion-5x5"})
    checks["new game creates a different session"] = newer["sessionId"] != sid
    _, original_again = http("GET", f"{base}/api/sessions/{sid}")
    checks["new game leaves the original session at the post-move state"] = original_again == moved
    evidence["newGameSessionId"] = newer["sessionId"]
    checks["stopping serve (SIGTERM) closes the port"] = stop_serve(proc2, args.port)

    with open(os.path.join(ws, "mansion-restart-evidence.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "evidence": evidence}, f, indent=2)
    for label, ok in checks.items():
        print(f"  {'ok  ' if ok else 'FAIL'} {label}")
    passed = all(checks.values())
    print(f"{'PASS' if passed else 'FAIL'} mansion restart check ({sum(checks.values())}/{len(checks)}) session {sid} evidence {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
