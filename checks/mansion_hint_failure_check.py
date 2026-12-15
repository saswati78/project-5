#!/usr/bin/env python3
"""P5/Mansion J4 and J5: the hint service is down (J4) or replies with a malformed body (J5).

    python3 checks/mansion_hint_failure_check.py --source SRC --workspace NEW_DIR

In every failing case the API answers 503 HINT_UNAVAILABLE and the stored game state is unchanged.

J4 (hint service stopped): HINT_URL points at a port with no listener. Nothing is started or stopped;
    the port is checked to be closed first. The API answers 503 HINT_UNAVAILABLE, the state is unchanged,
    and a move east is still accepted afterwards. The page is then checked in Chromium by
    checks/browser/mansion-hint-down.mjs (same API instance).
J5 (malformed or contract-violating reply): a fake hint service on 127.0.0.1 returns each body in CASES.
    Each case must reach the service (the request is counted), return 503 HINT_UNAVAILABLE, and leave the
    state unchanged. Two control cases (a valid model hint and a valid fallback with no hint) must return 200.

Uses a new SQLite database and the source copy built in NEW_DIR. Reuses the supplied w5lib helpers read-only,
and the chunked-body reader from mansion_hint_contract_check.py. Writes NEW_DIR/mansion-hint-failure.json.
Exit 0 only when every check passes. The workspace must be new.
"""
import argparse
import http.server
import json
import os
import socket
import subprocess
import sys
import threading

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)
PACKAGE = os.path.normpath(os.path.join(SOURCE, "..", "..", "..", "assets", "integrated-release"))
sys.path.insert(0, PACKAGE)
sys.path.insert(0, HERE)
import w5lib as w  # noqa: E402  (supplied, unchanged)
import mansion_hint_contract_check as contract  # noqa: E402  (P5 check; only read_body is used)

BROWSER = os.path.join(HERE, "browser")
MESSAGE = "The hint service is unavailable. The game is unchanged."
START_PERMITTED = ["east"]  # start (0,4): north is the wall (0,3); the board edge blocks south and west

# (label, HTTP status of the hint service, body bytes). Every case must be rejected with 503.
CASES = [
    ("not JSON", 200, b"this is not json"),
    ("JSON array instead of an object", 200, b"[]"),
    ("JSON string instead of an object", 200, b'"east"'),
    ("source is not model or fallback", 200, b'{"source":"bogus","hint":null}'),
    ("source missing", 200, b'{"hint":null}'),
    ("hint is a string, not an object", 200, b'{"source":"model","hint":"east"}'),
    ("hint without action", 200, b'{"source":"model","hint":{"explanation":"x"}}'),
    ("action type is not move", 200,
     b'{"source":"model","hint":{"action":{"type":"teleport","direction":"east"},"explanation":"x"}}'),
    ("direction is a compass word not in permittedDirections (north: wall)", 200,
     b'{"source":"model","hint":{"action":{"type":"move","direction":"north"},"explanation":"x"}}'),
    ("direction is not a compass direction (up)", 200,
     b'{"source":"model","hint":{"action":{"type":"move","direction":"up"},"explanation":"x"}}'),
    ("explanation empty", 200,
     b'{"source":"model","hint":{"action":{"type":"move","direction":"east"},"explanation":""}}'),
    ("explanation longer than 160 characters", 200,
     b'{"source":"model","hint":{"action":{"type":"move","direction":"east"},"explanation":"' + b"x" * 161 + b'"}}'),
    ("hint service answers HTTP 500", 500, b"boom"),
]
CONTROLS = [
    ("control: valid model hint east -> 200", 200,
     b'{"source":"model","hint":{"action":{"type":"move","direction":"east"},"explanation":"Head east."}}', 200, "east"),
    ("control: valid fallback with no hint -> 200", 200, b'{"source":"fallback","hint":null}', 200, None),
]


class FakeHint:
    """Answers every POST with the current status and body, and counts the requests it received."""

    def __init__(self):
        self.status = 200
        self.body = b""
        self.requests = 0
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                contract.read_body(self)
                fake.requests += 1
                self.send_response(fake.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(fake.body)))
                self.end_headers()
                self.wfile.write(fake.body)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()


def port_is_closed(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) != 0


def count_hint_warnings(log_path):
    """Counts HintClient warning entries by kind (each log line is a JSON entry; only Message is matched)."""
    kinds = {"malformed": "was malformed", "violatedContract": "violated the envelope contract",
             "unavailable": "Hint server unavailable", "returnedStatus": "Hint server returned"}
    counts = dict.fromkeys(kinds, 0)
    with open(log_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("Category") != "Academy.Api.HintClient":
                continue
            message = entry.get("Message", "")
            for kind, phrase in kinds.items():
                if phrase in message:
                    counts[kind] += 1
    return counts


def git_head(path):
    return subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def start_api(procs, build_dir, env, base_port, log_path):
    base = f"http://127.0.0.1:{base_port}"
    proc = procs.start("api", ["dotnet", w.api_dll(build_dir), "--urls", base],
                       cwd=os.path.join(build_dir, "Api"), env=env, log_path=log_path)
    if not w.wait_ready(base + "/health", 90, proc):
        w.fail("API did not start")
    return base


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

    results = []
    evidence = {"workspace": ws, "source": src, "sourceCommit": git_head(src), "j4": {}, "j5": []}

    def check(label, ok):
        results.append((label, bool(ok)))

    # ------------------------------------------------------------------ J4: service stopped (API)
    hint_port = w.free_port()
    check("J4 setup: nothing listens on the hint port (service stopped)", port_is_closed(hint_port))
    env_j4 = dict(env, HINT_URL=f"http://127.0.0.1:{hint_port}")
    with w.Processes() as procs:
        base = start_api(procs, build_dir, env_j4, w.free_port(), os.path.join(ws, "api-j4.log"))
        _, _, created = w.http("POST", base + "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
        sid = created["sessionId"]
        _, _, before = w.http("GET", f"{base}/api/sessions/{sid}")
        status, _, body = w.http("POST", f"{base}/api/sessions/{sid}/hint", {})
        _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
        evidence["j4"]["hint"] = {"httpStatus": status, "body": body}
        check("J4 hint with the service stopped -> 503", status == 503)
        check("J4 error code HINT_UNAVAILABLE", isinstance(body, dict) and body.get("code") == "HINT_UNAVAILABLE")
        check("J4 error carries a requestId", isinstance(body, dict) and str(body.get("requestId", "")).startswith("req-"))
        check("J4 stored state unchanged by the failed hint", after == before)

        status, _, moved = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "east"})
        evidence["j4"]["moveEast"] = {"httpStatus": status}
        check("J4 game still accepts a move east while the hint service is down", status == 200)
        check("J4 the move charged one move", status == 200 and moved["state"]["movesRemaining"] == 25)

        # Browser: the same API instance, the real page, Get a hint clicked with the service still down.
        proc = subprocess.run(["node", "mansion-hint-down.mjs", base], cwd=BROWSER,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        with open(os.path.join(ws, "browser-hint-down.log"), "w", encoding="utf-8") as fh:
            fh.write(proc.stdout + proc.stderr + f"\nexit {proc.returncode}\n")
        evidence["j4"]["browser"] = {"exit": proc.returncode, "summary": proc.stdout.strip().splitlines()[-1:]}
        check("J4 browser: page shows the unavailable message, state unchanged, move accepted (exit 0)",
              proc.returncode == 0)

    # ------------------------------------------------------------------ J5: malformed replies (fake service)
    fake = FakeHint()
    try:
        env_j5 = dict(env, HINT_URL=fake.url)
        with w.Processes() as procs:
            base = start_api(procs, build_dir, env_j5, w.free_port(), os.path.join(ws, "api-j5.log"))
            _, _, created = w.http("POST", base + "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
            sid = created["sessionId"]
            _, _, before = w.http("GET", f"{base}/api/sessions/{sid}")
            pos = before["state"]["position"]
            check("J5 setup: session at start (0,4), permitted only east",
                  (pos["x"], pos["y"]) == (0, 4) and before["state"]["hasKey"] is False)

            def ask():
                count = fake.requests
                status, _, body = w.http("POST", f"{base}/api/sessions/{sid}/hint", {})
                _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
                return status, body, fake.requests - count, after == before

            for label, status_code, raw in CASES:
                fake.status, fake.body = status_code, raw
                status, body, reached, unchanged = ask()
                code = body.get("code") if isinstance(body, dict) else None
                evidence["j5"].append({"case": label, "serviceStatus": status_code, "httpStatus": status,
                                       "code": code, "serviceRequests": reached, "stateUnchanged": unchanged})
                check(f"J5 {label}: service reached, 503 HINT_UNAVAILABLE",
                      reached == 1 and status == 503 and code == "HINT_UNAVAILABLE")
                check(f"J5 {label}: stored state unchanged", unchanged)

            for label, status_code, raw, expect_status, expect_direction in CONTROLS:
                fake.status, fake.body = status_code, raw
                status, body, reached, unchanged = ask()
                direction = None
                if isinstance(body, dict) and isinstance(body.get("hint"), dict):
                    direction = body["hint"].get("action", {}).get("direction")
                evidence["j5"].append({"case": label, "serviceStatus": status_code, "httpStatus": status,
                                       "direction": direction, "serviceRequests": reached,
                                       "stateUnchanged": unchanged})
                check(label, status == expect_status and direction == expect_direction and reached == 1)
                check(f"{label}: stored state unchanged", unchanged)

            evidence["j5ApiWarnings"] = count_hint_warnings(os.path.join(ws, "api-j5.log"))
    finally:
        fake.close()

    for label, ok in results:
        w.say(f"  {'ok  ' if ok else 'FAIL'} {label}")
    passed = all(ok for _, ok in results)
    evidence["checks"] = {label: ok for label, ok in results}
    evidence["passed"] = passed
    w.write_json(os.path.join(ws, "mansion-hint-failure.json"), evidence)
    w.say(f"{'PASS' if passed else 'FAIL'} mansion hint failure checks "
          f"({sum(ok for _, ok in results)}/{len(results)}) workspace {ws}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
