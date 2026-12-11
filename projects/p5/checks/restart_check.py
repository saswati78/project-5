#!/usr/bin/env python3
"""P5 owned: real stop-and-restart check with the supplied `run.py serve` command and a retained database.

    python3 restart_check.py --source SRC --workspace NEW_DIR [--port 5071]

1. Start `run.py serve` on NEW_DIR (new database, explicit migration).
2. Create a session, play East, record the full envelope (the "before" state).
3. Stop the serve process (SIGTERM, the same as Ctrl+C in the terminal) and confirm the port is closed.
4. Start `run.py serve` again on the SAME workspace (the retained database is reused).
5. GET the original session ID and compare every field with the "before" state.
6. Press New game (POST a new session) and confirm the original session is still unchanged.
Writes restart-evidence.json and the serve logs in NEW_DIR. Exit 0 only if every check passes.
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--port", type=int, default=5071)
    args = ap.parse_args()
    ws = os.path.abspath(args.workspace)
    if os.path.exists(ws) and os.listdir(ws):
        raise SystemExit(f"FAIL {ws} exists and is not empty")
    os.makedirs(ws)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    checks, evidence = {}, {"workspace": ws, "port": args.port}

    # Run 1: create, play East, record the envelope before stopping.
    proc1, base, _ = start_serve(src, ws, args.port, "serve-run1.log")
    _, created = http("POST", base + "/api/sessions", {"boardId": "reference"})
    sid = created["sessionId"]
    _, east = http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "east"})
    _, before = http("GET", f"{base}/api/sessions/{sid}")
    evidence.update(sessionId=sid, before=before, createdStatus=201)
    checks["run 1: East returned the envelope that GET shows"] = east == before
    checks["run 1: stopping serve closes the port"] = stop_serve(proc1, args.port)
    evidence["dbRowAfterRun1"] = db_row(db, sid)

    # Run 2: same command, same workspace, same database file.
    proc2, base, log2 = start_serve(src, ws, args.port, "serve-run2.log")
    status, after = http("GET", f"{base}/api/sessions/{sid}")
    evidence.update(afterRestartStatus=status, after=after)
    fields = ["sessionId", "boardId", "state"]
    per_field = {}
    for f in fields:
        per_field[f] = {"before": before.get(f), "after": after.get(f) if isinstance(after, dict) else None,
                        "equal": isinstance(after, dict) and before.get(f) == after.get(f)}
    for f in ("position", "movesRemaining", "score", "collected", "status"):
        b, a = before["state"].get(f), after["state"].get(f) if isinstance(after, dict) else None
        per_field[f"state.{f}"] = {"before": b, "after": a, "equal": b == a}
    evidence["fieldComparison"] = per_field
    checks["restart: GET of the original session ID returns 200"] = status == 200
    checks["restart: every field equals the state before the stop"] = all(v["equal"] for v in per_field.values())
    checks["restart: whole envelope equal"] = after == before
    checks["restart: database file still exists (retained)"] = os.path.isfile(db)

    # New game is not a reset: it creates a new session and the original stays readable and unchanged.
    _, newer = http("POST", base + "/api/sessions", {"boardId": "reference"})
    _, original_again = http("GET", f"{base}/api/sessions/{sid}")
    checks["New game creates a different session ID"] = newer["sessionId"] != sid
    checks["New game leaves the original session unchanged"] = original_again == before
    evidence["newGameSessionId"] = newer["sessionId"]
    evidence["dbRowAfterRun2"] = db_row(db, sid)
    checks["database holds both sessions after New game"] = db_row(db, newer["sessionId"])["rowForSession"] is not None
    checks["stopping run 2 closes the port"] = stop_serve(proc2, args.port)

    with open(os.path.join(ws, "serve-run2.log"), encoding="utf-8") as fh:
        log_text = fh.read()
    evidence["serveRun2Lines"] = [ln for ln in log_text.splitlines() if "migrate" in ln.lower() or "database" in ln.lower()
                                  or "Reusing" in ln or "Created" in ln][:12]
    checks["run 2 reused the retained database"] = "Reusing retained database" in log_text

    passed = all(checks.values())
    evidence["checks"] = checks
    evidence["passed"] = passed
    with open(os.path.join(ws, "restart-evidence.json"), "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=2)
        fh.write("\n")
    for name, ok in checks.items():
        print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    print(f"{'PASS' if passed else 'FAIL'} stop/restart check, session {sid}; evidence {ws}/restart-evidence.json")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
