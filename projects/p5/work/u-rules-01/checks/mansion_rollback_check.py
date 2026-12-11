#!/usr/bin/env python3
"""P5-owned Haunted Mansion rollback check (R7).

    python3 checks/mansion_rollback_check.py --workspace NEW_DIR --session-id ID --saved-envelope FILE

What it does, in order:
  1. Exports the retained Mansion data volume (read-only: podman volume export) and extracts a SEPARATE
     copy under NEW_DIR/data. The original volume is never mounted writable and never modified.
  2. Confirms the recorded known-good image ID (PROJECT-STATUS.md) before using it.
  3. Runs the known-good image as its own container (name chosen here, removed at the end) on the copy.
  4. Sends GET requests only: the Mansion session, the Mansion board, the Mansion page. No Mansion
     action and no hint request is sent to the old image.
  5. Compares the returned envelope with the saved envelope: strictly, and on the core state fields
     (position, movesRemaining, score, collected, status).
  6. Checks the live candidate on CANDIDATE_PORT with a GET only (it is not stopped or changed).
Exit 0 when the old image returns HTTP 200 for the session and the core fields and identifiers equal the
saved envelope. The strict result is reported separately and is not hidden.
"""
import argparse
import http.client
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request

KNOWN_GOOD_IMAGE = "localhost/academy-w5-api:known-good-6ec2de92c9ca"
KNOWN_GOOD_ID = "ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5"  # PROJECT-STATUS.md
CORE = ("position", "movesRemaining", "score", "collected", "status")
sys.dont_write_bytecode = True


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        return None, str(e)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def free_port():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--volume", default="academy-w5-rel-e248d86f-data")
    ap.add_argument("--session-id", required=True)
    ap.add_argument("--saved-envelope", required=True)
    ap.add_argument("--candidate-port", type=int, default=56781)
    args = ap.parse_args()
    if os.path.exists(args.workspace) and os.listdir(args.workspace):
        print("FAIL workspace must be a new or empty directory")
        return 1
    os.makedirs(os.path.join(args.workspace, "data"))
    ws = args.workspace
    result = {"workspace": ws, "volume": args.volume, "sessionId": args.session_id,
              "knownGoodImage": KNOWN_GOOD_IMAGE}

    # 2. Image identity
    image_id = run(["podman", "image", "inspect", KNOWN_GOOD_IMAGE, "--format", "{{.Id}}"]).stdout.strip()
    result["knownGoodImageId"] = image_id
    result["knownGoodImageIdAsRecorded"] = image_id == KNOWN_GOOD_ID
    if image_id != KNOWN_GOOD_ID:
        print(f"FAIL known-good image ID {image_id} does not match the recorded ID")
        return 1

    # 1. Separate copy of the retained volume (export is read-only)
    tar = os.path.join(ws, "volume.tar")
    exported = run(["podman", "volume", "export", args.volume, "--output", tar])
    if exported.returncode != 0:
        print(f"FAIL volume export: {exported.stderr.strip()}")
        return 1
    result["volumeTarSha256"] = run(["sha256sum", tar]).stdout.split()[0]
    run(["tar", "-xf", tar, "-C", os.path.join(ws, "data")], check=True)

    # Run the old image on the copy only
    name = "academy-w5-r7-known-good-" + secrets.token_hex(4)
    port = free_port()
    data_dir = os.path.abspath(os.path.join(ws, "data"))
    started = run(["podman", "run", "-d", "--name", name, "-p", f"127.0.0.1:{port}:8080", "-v", f"{data_dir}:/data",
                   "-e", "STORE=sqlite", "-e", "GAME_DB=/data/game.db", "-e", "LAB_ENV=r7-rollback-copy",
                   KNOWN_GOOD_IMAGE])
    if started.returncode != 0:
        print(f"FAIL could not start the known-good container: {started.stderr.strip()}")
        return 1
    result["oldContainer"] = name
    try:
        for _ in range(60):
            status, _ = get(f"http://127.0.0.1:{port}/health")
            if status == 200:
                break
            time.sleep(1)
        result["oldHealth"] = get(f"http://127.0.0.1:{port}/health")[0]

        base = f"http://127.0.0.1:{port}"
        status, body = get(f"{base}/api/sessions/{args.session_id}")
        saved = json.load(open(args.saved_envelope, encoding="utf-8"))
        returned = json.loads(body) if status == 200 else None
        result["oldGetSession"] = status
        if returned is not None:
            result["returned"] = returned
            result["saved"] = saved
            result["strictEqual"] = returned == saved
            result["coreFieldsEqual"] = (
                all(returned["state"].get(k) == saved["state"].get(k) for k in CORE)
                and returned.get("sessionId") == saved["sessionId"] and returned.get("boardId") == saved["boardId"])
            result["mansionOnlyFieldsMissing"] = [k for k in ("hasKey", "doorOpen", "ghostsEncountered")
                                                  if k not in returned["state"]]
        result["oldGetMansionBoard"] = get(f"{base}/api/boards/mansion-5x5")[0]
        result["oldGetMansionPage"] = get(f"{base}/mansion.html")[0]
        result["oldLog"] = run(["podman", "logs", name]).stdout[-2000:]
    finally:
        run(["podman", "stop", "-t", "10", name])
        run(["podman", "rm", "-f", name])
        result["oldContainerRemoved"] = run(["podman", "ps", "-a", "--format", "{{.Names}}"]).stdout.find(name) < 0

    # 6. Live candidate: GET only
    cstatus, cbody = get(f"http://127.0.0.1:{args.candidate_port}/api/sessions/{args.session_id}")
    result["candidateGetSession"] = cstatus
    result["candidateStrictEqual"] = (cstatus == 200 and json.loads(cbody) == saved)

    passed = (result.get("oldGetSession") == 200 and result.get("coreFieldsEqual") is True
              and result.get("oldGetMansionBoard") == 404 and result.get("oldGetMansionPage") == 404
              and result["candidateStrictEqual"] and result["oldContainerRemoved"])
    result["passed"] = passed
    with open(os.path.join(ws, "rollback-mansion.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, sort_keys=True)
    for key in ("knownGoodImageIdAsRecorded", "oldGetSession", "strictEqual", "coreFieldsEqual",
                "mansionOnlyFieldsMissing", "oldGetMansionBoard", "oldGetMansionPage",
                "candidateGetSession", "candidateStrictEqual", "oldContainerRemoved"):
        print(f"  {key}: {result.get(key)}")
    print(f"{'PASS' if passed else 'FAIL'} mansion rollback check; summary {ws}/rollback-mansion.json")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
