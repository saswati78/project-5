#!/usr/bin/env python3
"""R7 rollback drill for the Haunted Mansion release (Mansion only).

Runs in an isolated release workspace (its own Podman pod and data volume). It never touches the
retained database, the live candidate on port 56781, the reference pod on 59765, or any other pod.

Stages, in one workspace with one data volume:
  1. v1  (mansion-candidate-802b199d42c8): create a Mansion session and make two moves.
  2. v2  (mansion-candidate-r7-v2-c185e340bfa3): the same session must read back equal.
  3. v1  rollback: the same session must read back equal.
  4. v2  restore: the same session must read back equal.

At every stage the script records: the wrapper command and exit code, the image ID, the running
release header, the database checksum, and the session envelope. A failed step stops the drill.
Nothing is retried or edited to pass.
"""
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

P5 = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/projects/p5"
WS = os.path.join(P5, "work", "r7-rollback-01")
RELEASE = os.path.join(P5, "source", "release", "p5_release.py")
EV = os.path.join(P5, "source", "evidence", "mansion-only", "r7-rollback")
V1 = "localhost/academy-w5-api:mansion-candidate-802b199d42c8"
V2 = "localhost/academy-w5-api:mansion-candidate-r7-v2-c185e340bfa3"
MOVES = ["east", "north"]

os.makedirs(EV, exist_ok=True)
log_path = os.path.join(EV, "drill-log.txt")
results = {"workspace": "work/r7-rollback-01", "stages": [], "passed": False}


def say(msg):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def cmd(args, name):
    """Run a wrapper command, keep its full output, return the exit code."""
    say(f"RUN {' '.join(args)}")
    proc = subprocess.run(["python3", RELEASE] + args, capture_output=True, text=True)
    with open(os.path.join(EV, name), "w", encoding="utf-8") as fh:
        fh.write(proc.stdout + proc.stderr)
    say(f"EXIT {proc.returncode} (output in {name})")
    return proc.returncode


def http(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
            try:
                return resp.status, dict(resp.headers), json.loads(raw or b"null")
            except ValueError:
                return resp.status, dict(resp.headers), raw.decode(errors="replace")
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read().decode(errors="replace")


def latest_deployment():
    records = sorted(glob.glob(os.path.join(WS, "deployments", "deployment-*.json")), key=os.path.getmtime)
    if not records:
        return None
    with open(records[-1], encoding="utf-8") as fh:
        return records[-1], json.load(fh)


def image_id(tag):
    out = subprocess.run(["podman", "image", "inspect", tag, "--format", "{{.Id}}"], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else f"unavailable: {out.stderr.strip()}"


def db_checksum():
    state = json.load(open(os.path.join(WS, "release-state.json"), encoding="utf-8"))
    volume = state["name"] + "-data"
    mount = subprocess.run(["podman", "volume", "inspect", volume, "--format", "{{.Mountpoint}}"],
                           capture_output=True, text=True).stdout.strip()
    path = os.path.join(mount, "game.db")
    if not os.path.isfile(path):
        return {"volume": volume, "error": f"no game.db at {path}"}
    with open(path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    return {"volume": volume, "file": path, "sha256": digest, "bytes": os.path.getsize(path)}


def fail(stage, why):
    say(f"FAIL stage {stage['name']}: {why}")
    stage["result"] = f"FAIL: {why}"
    results["passed"] = False
    results["failure"] = {"stage": stage["name"], "why": why}
    with open(os.path.join(EV, "r7-result.json"), "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    sys.exit(1)


def main():
    if os.path.exists(log_path):
        os.remove(log_path)
    envelope = None
    session_id = None
    plan = [("v1-initial", V1), ("v2-upgrade", V2), ("v1-rollback", V1), ("v2-restore", V2)]
    for index, (name, image) in enumerate(plan, start=1):
        stage = {"name": name, "image": image, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        results["stages"].append(stage)
        say(f"=== stage {index} {name}: select and sync {image}")
        code = cmd(["select", "--workspace", WS, "--image", image], f"{index}-{name}.select.log")
        stage["select_exit"] = code
        if code != 0:
            fail(stage, f"select exited {code}")
        code = cmd(["sync", "--workspace", WS], f"{index}-{name}.sync.log")
        stage["sync_exit"] = code
        if code != 0:
            fail(stage, f"sync exited {code}")
        record = latest_deployment()
        if record is None:
            fail(stage, "no deployment record after sync")
        path, dep = record
        base = dep["serviceUrl"]
        stage["deployment_record"] = os.path.relpath(path, WS)
        stage["service_url"] = base
        stage["runtime_image_id"] = dep.get("runtimeImageId")
        stage["selected_image_id"] = image_id(image)
        status, headers, health = http("GET", base + "/health")
        stage["health"] = {"status": status, "release": headers.get("X-Lab-Release")}
        expected = "mansion-candidate-r7-v2" if image == V2 else "mansion-candidate"
        if status != 200 or headers.get("X-Lab-Release") != expected:
            fail(stage, f"health {status} release {headers.get('X-Lab-Release')!r}, expected {expected!r}")
        stage["db"] = db_checksum()
        if envelope is None:
            status, _, created = http("POST", base + "/api/sessions", {"boardId": "mansion-5x5"})
            stage["create"] = {"status": status}
            if status != 201 and status != 200:
                fail(stage, f"create session returned {status}")
            session_id = created["sessionId"]
            for direction in MOVES:
                status, _, moved = http("POST", f"{base}/api/sessions/{session_id}/actions",
                                        {"type": "move", "direction": direction})
                stage.setdefault("moves", []).append({"direction": direction, "status": status})
                if status != 200:
                    fail(stage, f"move {direction} returned {status}")
            status, _, envelope = http("GET", f"{base}/api/sessions/{session_id}")
            if status != 200:
                fail(stage, f"read session returned {status}")
            stage["session_id"] = session_id
            stage["envelope"] = envelope
            stage["result"] = "PASS: session created on v1, two moves recorded"
        else:
            status, _, current = http("GET", f"{base}/api/sessions/{session_id}")
            stage["session_status"] = status
            stage["envelope"] = current
            if status != 200:
                fail(stage, f"read session returned {status}")
            equal = current == envelope
            stage["envelope_equal_to_stage1"] = equal
            if not equal:
                fail(stage, "session envelope differs from stage 1")
            stage["result"] = "PASS: same session, envelope equal to stage 1"
        say(f"{stage['result']} | release {headers.get('X-Lab-Release')} | db {stage['db'].get('sha256')}")
        stage["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    code = cmd(["stop", "--workspace", WS], "5-stop.log")
    results["stop_exit"] = code
    results["passed"] = code == 0 and all(s.get("result", "").startswith("PASS") for s in results["stages"])
    with open(os.path.join(EV, "r7-result.json"), "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    say(f"DRILL {'PASS' if results['passed'] else 'FAIL'}")


if __name__ == "__main__":
    main()
