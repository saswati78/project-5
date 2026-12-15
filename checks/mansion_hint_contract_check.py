#!/usr/bin/env python3
"""P5/Mansion check: the API only accepts hint directions that the C# server permitted (decision C).

    python3 mansion_hint_contract_check.py --source SRC --workspace NEW_DIR

Starts the real .NET API (new SQLite database, explicit --migrate) with HINT_URL pointing at a fake hint
service that records every request and answers with a reply chosen by the test case. For a mansion
session at (3,1) without the key, the only permitted direction is south:

  * north (the locked door, legal on the board but not permitted) -> 503 HINT_UNAVAILABLE, state unchanged
  * east  (the wall at (4,1))                                      -> 503 HINT_UNAVAILABLE, state unchanged
  * south (permitted)                                              -> 200, hint south, source model
  * the request the API sent contains only permittedDirections, position, target and stateVersion:
    no board, no walls, no state, and permittedDirections is exactly ["south"].
Exit 0 only when every check passes. The workspace must be new.
"""
import argparse
import http.server
import json
import os
import sys
import threading

sys.dont_write_bytecode = True
PACKAGE = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402

ROUTE_TO_31 = ["east", "north", "east", "east", "north", "north"]  # E N E(ghost A) E(clue-3) N N -> (3,1), no key


def reply_for(direction):
    return json.dumps({"source": "model", "requestId": "fake", "hint": {
        "action": {"type": "move", "direction": direction}, "explanation": f"Fake service chose {direction}."}}).encode()


def read_body(handler):
    """HttpClient sends JSON bodies with chunked transfer encoding (no Content-Length), so decode both."""
    if handler.headers.get("Transfer-Encoding", "").lower() == "chunked":
        data = b""
        while True:
            size = int(handler.rfile.readline().strip().split(b";")[0], 16)
            if size == 0:
                handler.rfile.readline()
                return data
            data += handler.rfile.read(size)
            handler.rfile.readline()
    return handler.rfile.read(int(handler.headers.get("Content-Length", 0)))


class FakeHint:
    def __init__(self):
        self.reply = reply_for("south")
        self.requests = []
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                fake.requests.append(json.loads(read_body(self) or b"null"))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(fake.reply)))
                self.end_headers()
                self.wfile.write(fake.reply)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    args = ap.parse_args()
    ws = w.new_workspace(args.workspace)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    env = dict(os.environ, STORE="sqlite", GAME_DB=db)
    build_dir = w.short_build_dir()
    w.copy_source(src, build_dir)
    w.build(build_dir, os.path.join(ws, "build.log"))
    w.run(["dotnet", w.api_dll(build_dir), "--migrate"], cwd=os.path.join(build_dir, "Api"), env=env,
          log=os.path.join(ws, "migrate.log"))

    fake = FakeHint()
    results = []
    try:
        port = w.free_port()
        base = f"http://127.0.0.1:{port}"
        env.update(HINT_URL=fake.url, TRAINING_FAILURES="1", LAB_ENV="local-rehearsal")
        with w.Processes() as procs:
            api = procs.start("api", ["dotnet", w.api_dll(build_dir), "--urls", base],
                              cwd=os.path.join(build_dir, "Api"), env=env, log_path=os.path.join(ws, "api.log"))
            if not w.wait_ready(base + "/health", 90, api):
                w.fail("API did not start")
            _, _, created = w.http("POST", base + "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
            sid = created["sessionId"]
            for d in ROUTE_TO_31:
                status, _, env_ = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": d})
                if status != 200:
                    w.fail(f"setup move {d} returned {status}")
            _, _, before = w.http("GET", f"{base}/api/sessions/{sid}")
            pos = before["state"]["position"]
            results.append(("setup: session is at (3,1) without the key",
                            (pos["x"], pos["y"]) == (3, 1) and before["state"]["hasKey"] is False))

            def hint_with(direction):
                fake.reply = reply_for(direction)
                return w.http("POST", f"{base}/api/sessions/{sid}/hint", {})

            status, _, body = hint_with("north")
            results.append(("north (locked door, not permitted) -> 503", status == 503))
            results.append(("north -> code HINT_UNAVAILABLE",
                            isinstance(body, dict) and body.get("code") == "HINT_UNAVAILABLE"))
            _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
            results.append(("north: stored state unchanged", after == before))

            status, _, body = hint_with("east")
            results.append(("east (wall at 4,1, not permitted) -> 503", status == 503))
            _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
            results.append(("east: stored state unchanged", after == before))

            status, _, body = hint_with("south")
            results.append(("south (permitted) -> 200", status == 200))
            results.append(("south: hint direction is south",
                            isinstance(body, dict) and body.get("hint", {}).get("action", {}).get("direction") == "south"))
            _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
            results.append(("south: a hint never moves the player", after == before))

            # What the hint service received on the last (permitted) request.
            sent = fake.requests[-1]
            results.append(("request keys are exactly permittedDirections, position, target, stateVersion",
                            sorted(sent.keys()) == ["permittedDirections", "position", "stateVersion", "target"]))
            results.append(("permittedDirections is exactly [south]", sent.get("permittedDirections") == ["south"]))
            results.append(("position is (3,1)", sent.get("position") == {"x": 3, "y": 1}))
            results.append(("target is the key at (2,4)",
                            sent.get("target") == {"x": 2, "y": 4, "label": "the key"}))
    finally:
        fake.close()

    for label, ok in results:
        w.say(f"  {'ok  ' if ok else 'FAIL'} {label}")
    passed = all(ok for _, ok in results)
    w.say(f"{'PASS' if passed else 'FAIL'} mansion hint contract checks ({sum(ok for _, ok in results)}/{len(results)}) workspace {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
