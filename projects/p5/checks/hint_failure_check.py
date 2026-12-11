#!/usr/bin/env python3
"""P5 owned check: hint failure handling through the real API process.

Usage (from anywhere):
    python3 hint_failure_check.py --source SRC --workspace NEW_DIR

Starts the .NET API (new SQLite database, explicit --migrate) pointed at three hint backends:
  * unavailable : nothing listens on the hint port          -> expect 503 HINT_UNAVAILABLE
  * malformed   : 200 with a non-JSON body                  -> expect 503 HINT_UNAVAILABLE (not 500)
  * wrong-shape : 200 with a JSON array (not an object)     -> expect 503 HINT_UNAVAILABLE (not 500)
  * bad-envelope: 200 JSON object with direction "up"       -> expect 503 HINT_UNAVAILABLE (contract violation)
For each backend it creates a session, plays East, requests a hint, then GETs the session again and
checks the stored state is unchanged. Exit 0 only when every check passes. The workspace must be new.
"""
import argparse
import json
import os
import sys
import threading
import http.server

sys.dont_write_bytecode = True
PACKAGE = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402

BODIES = {
    "malformed": (200, b"this is not json"),
    "wrong-shape": (200, b"[1, 2, 3]"),
    "bad-envelope": (200, json.dumps({"source": "model", "requestId": "x", "hint": {
        "action": {"type": "move", "direction": "up"}, "explanation": "Up is not a legal direction."}}).encode()),
}


def fake_hint_server(body_status, body_bytes):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.send_response(body_status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body_bytes)))
            self.end_headers()
            self.wfile.write(body_bytes)

        def log_message(self, *args):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run_case(name, src, ws, hint_url, results):
    db = os.path.join(ws, name, "data", "game.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    env = dict(os.environ, STORE="sqlite", GAME_DB=db)
    build_dir = w.short_build_dir()
    w.copy_source(src, build_dir)
    w.build(build_dir, os.path.join(ws, name, "build.log"))
    w.run(["dotnet", w.api_dll(build_dir), "--migrate"], cwd=os.path.join(build_dir, "Api"), env=env,
          log=os.path.join(ws, name, "migrate.log"))
    port = w.free_port()
    base = f"http://127.0.0.1:{port}"
    env.update(HINT_URL=hint_url, TRAINING_FAILURES="1", LAB_ENV="local-rehearsal")
    with w.Processes() as procs:
        api = procs.start("api", ["dotnet", w.api_dll(build_dir), "--urls", base],
                          cwd=os.path.join(build_dir, "Api"), env=env, log_path=os.path.join(ws, name, "api.log"))
        if not w.wait_ready(base + "/health", 90, api):
            w.fail(f"API did not start for {name}")
        _, _, created = w.http("POST", base + "/api/sessions", {"boardId": "reference"})
        sid = created["sessionId"]
        _, _, east = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "east"})
        status, _, body = w.http("POST", f"{base}/api/sessions/{sid}/hint", {})
        _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
    checks = {
        "hint status is 503": status == 503,
        "hint code is HINT_UNAVAILABLE": isinstance(body, dict) and body.get("code") == "HINT_UNAVAILABLE",
        "hint error has a requestId": isinstance(body, dict) and bool(body.get("requestId")),
        "stored state unchanged by hint failure": after == east,
    }
    for label, ok in checks.items():
        w.say(f"  {'ok  ' if ok else 'FAIL'} {name}: {label} (got status {status}, body {json.dumps(body)[:120]})")
        results.append(ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    args = ap.parse_args()
    ws = w.new_workspace(args.workspace)
    src = os.path.abspath(args.source)
    results = []

    unavailable_port = w.free_port()  # nothing listens here
    run_case("unavailable", src, ws, f"http://127.0.0.1:{unavailable_port}", results)
    for name, (status, body) in BODIES.items():
        srv = fake_hint_server(status, body)
        try:
            run_case(name, src, ws, f"http://127.0.0.1:{srv.server_address[1]}", results)
        finally:
            srv.shutdown()

    passed = all(results)
    w.say(f"{'PASS' if passed else 'FAIL'} hint failure checks ({sum(results)}/{len(results)}) workspace {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
