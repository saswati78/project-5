#!/usr/bin/env python3
"""Haunted Mansion release adapter (Mansion-only). Lives in the P5 repository.

The supplied package (assets/integrated-release/release.py) is NOT modified and is used only for its generic
helpers (workspace state, git helpers, select, stop, the Podman and archive reconcile, the deployment record
index). Everything that checked or played the retired 3x3 board is replaced here:
  * pipeline: Mansion rules tests, hint-service tests, Mansion HTTP (H1-H16, J7), hint contract (J6),
    restart (R6), publish and image build with the OCI revision label;
  * sync: the supplied reconcile steps, then the Mansion check only (no reference check);
  * check: the Mansion check only.
Reconcile replaces reconcile_podman so the hint image is keyed by the hash of hint-server/.

    python3 p5_release.py init     --workspace W --from REPO --branch haunted-mansion
    python3 p5_release.py pipeline --workspace W
    python3 p5_release.py select   --workspace W --image IMAGE
    python3 p5_release.py sync     --workspace W
    python3 p5_release.py check    --workspace W [--board mansion-5x5]
    python3 p5_release.py stop     --workspace W
"""
import argparse
import glob
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True
PACKAGE = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402
import release as R  # noqa: E402  (supplied adapter, used unchanged except for the functions replaced below)

HERE = os.path.dirname(os.path.abspath(__file__))
P5_SOURCE = os.path.dirname(HERE)  # the P5 repository root (contains checks/, Rules.*, Tests.Mansion/)
HINT_SOURCE_LABEL = "academy.hint.source-sha256"
MANSION = "mansion-5x5"


# --------------------------------------------------------------------------- stale hint image fix
def hint_source_hash(source):
    """SHA-256 over every file at the top level of hint-server/ (names and bytes). Tests are not in the image."""
    folder = os.path.join(source, "hint-server")
    digest = hashlib.sha256()
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            digest.update(name.encode("utf-8") + b"\0")
            with open(path, "rb") as fh:
                digest.update(fh.read())
            digest.update(b"\0")
    return digest.hexdigest()


def hint_image_tag(source):
    digest = hint_source_hash(source)
    return f"localhost/academy-w5-hint:src-{digest[:12]}", digest


def ensure_hint_image(source, log):
    """Use the tagged image only when its label matches the current hash; otherwise rebuild it."""
    tag, digest = hint_image_tag(source)
    if subprocess.run(["podman", "image", "exists", tag]).returncode == 0:
        label = subprocess.run(["podman", "image", "inspect", tag, "--format",
                                '{{index .Labels "%s"}}' % HINT_SOURCE_LABEL],
                               capture_output=True, text=True).stdout.strip()
        if label == digest:
            return tag, digest, "reused (label matches the source hash)"
        subprocess.run(["podman", "rmi", "-f", tag], capture_output=True)
    w.run(["podman", "build", "-t", tag, "--label", f"{HINT_SOURCE_LABEL}={digest}",
           os.path.join(source, "hint-server")], log=log)
    return tag, digest, "built from the current hint-server source"


def verify_hint_image(source, tag, log):
    """Runs the hint contract tests inside the image (node is the image's own runtime)."""
    tests = os.path.join(source, "hint-server", "test")
    if not os.path.isdir(tests):
        return True, ["no hint contract tests in this source (nothing to run)"]
    result = w.run(["podman", "run", "--rm", "--entrypoint", "node", "-v", f"{tests}:/hint/test:ro", tag,
                    "--test", "test/contract.test.mjs"], log=log, check=False)
    summary = [line for line in result.stdout.splitlines() if line.startswith(("# pass", "# fail", "# tests"))]
    return result.returncode == 0, summary


def reconcile_podman(ws, state, want):
    """Same as the supplied reconcile_podman, with a hash-keyed hint image that is verified before use."""
    name, port = state["name"], state["localPort"]
    volume = name + "-data"  # retained: never removed by this adapter
    log = os.path.join(ws, "runtime", "containers.log")
    source = os.path.join(ws, "source")
    tag, digest, how = ensure_hint_image(source, log)
    ok, summary = verify_hint_image(source, tag, log)
    if not ok:
        w.fail(f"hint image {tag} failed its contract tests (see {log}); it is not run")
    w.say(f"hint image: {tag} ({how}); contract tests in the image: {' / '.join(summary)}")
    w.write_json(os.path.join(ws, "runtime", "hint-image.json"), {"image": tag, "sourceSha256": digest, "how": how,
                                                                 "contractTests": summary})
    w.run(["podman", "pod", "create", "--name", name, "-p", f"{port}:8080"], log=log)
    w.say(f"init container: {want['migrate']} --migrate (volume {volume})")
    w.say("  " + w.run(["podman", "run", "--rm", "--pod", name, "-v", f"{volume}:/data", want["migrate"], "--migrate"],
                       log=log).stdout.strip().replace("\n", " / "))
    w.run(["podman", "run", "-d", "--pod", name, "--name", name + "-hint", "-e", f"HINT_MODE={want['hintMode']}",
           "-e", "HINT_PORT=5056", tag], log=log)
    w.run(["podman", "run", "-d", "--pod", name, "--name", name + "-api", "-v", f"{volume}:/data",
           "-e", "HINT_URL=http://127.0.0.1:5056", "-e", f"LAB_ENV={want['labEnv']}", want["app"]], log=log)
    runtime_id = w.run(["podman", "inspect", name + "-api", "--format", "{{.Image}}"]).stdout.strip()
    return f"http://127.0.0.1:{port}", runtime_id, f"podman volume {volume}"


# --------------------------------------------------------------------------- init
def init_from(args):
    """init --from REPO --branch BRANCH: the workspace source is the committed tree of that branch."""
    ws = w.new_workspace(args.workspace)
    w.which_or_fail("git", "Install Git.")
    source, config = os.path.join(ws, "source"), os.path.join(ws, "configuration")
    data = subprocess.run(["git", "-C", os.path.abspath(args.source_repo), "archive", args.branch],
                          capture_output=True, check=False)
    if data.returncode != 0:
        w.fail(f"git archive {args.branch} failed in {args.source_repo}: {data.stderr.decode(errors='replace').strip()}")
    os.makedirs(source)
    with tarfile.open(fileobj=io.BytesIO(data.stdout)) as tar:
        tar.extractall(source)
    shutil.copytree(R.GITOPS, config)
    for repo, message in ((source, f"Source from {args.branch}"), (config, "Initial configuration (no image selected)")):
        R.git(repo, "init", "-q", "-b", "main")
        R.ensure_identity(repo)
        R.git(repo, "add", "-A")
        R.git(repo, "commit", "-q", "-m", message)
    R.save_state(ws, {"created": R.now(), "imageMode": "podman" if R.podman_ok() else "local-archive",
                      "localPort": w.free_port(),
                      "name": "academy-w5-rel-" + hashlib.sha1(ws.encode()).hexdigest()[:8],
                      "sourceBranch": args.branch})
    w.say(f"source:        {source} (from {args.branch}; commit {R.git(source, 'rev-parse', 'HEAD')})")
    w.say(f"configuration: {config}")
    w.say(f"image kind:    {R.load_state(ws)['imageMode']}")
    return 0


# --------------------------------------------------------------------------- mansion stages
def run_logged(name, cmd, attempt, cwd=None, env=None):
    log = os.path.join(attempt, f"{name}.log")
    result = w.run(cmd, cwd=cwd, env=env, log=log, check=False)
    return {"exit": result.returncode, "log": f"{name}.log"}


def serve_and_run_mansion_http(source, attempt):
    """run.py serve on the candidate source (TRAINING_FAILURES=1), then Tests.Mansion against it."""
    ws_serve = os.path.join(attempt, "serve")
    port = w.free_port()
    base = f"http://127.0.0.1:{port}"
    log = open(os.path.join(attempt, "mansion-http-serve.log"), "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, os.path.join(PACKAGE, "run.py"), "serve", "--workspace", ws_serve,
                             "--source", source, "--hint-mode", "success", "--port", str(port)],
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        if not w.wait_ready(base + "/health", 300, proc):
            return {"exit": 1, "detail": "serve did not become ready"}
        env = dict(os.environ, BASE_URL=base, TRAINING_FAILURES="1")
        out = os.path.join(attempt, "mansion-http.log")
        result = w.run(["dotnet", "run", "--project", os.path.join(source, "Tests.Mansion", "Tests.Mansion.csproj")],
                       env=env, log=out, check=False)
        return {"exit": result.returncode, "log": "mansion-http.log"}
    finally:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        log.close()


def rules_stages(source, attempt):
    """Stage A: Mansion rules (U1-U25) and the hint-service contract tests."""
    return {
        "rules-mansion": run_logged("rules-mansion",
            ["dotnet", "test", os.path.join(source, "Rules.Mansion.Tests", "Rules.Mansion.Tests.csproj")], attempt),
        "hint-contract-node": run_logged("hint-contract-node", ["npm", "test"], attempt,
                                         cwd=os.path.join(source, "hint-server")),
    }


def mansion_stages_after_build(source, attempt):
    """Stage C: Mansion HTTP (H1-H16, J7), hint contract on the API (J6), restart (R6)."""
    stages = {}
    stages["mansion-http"] = serve_and_run_mansion_http(source, attempt)
    stages["mansion-hint-contract"] = run_logged("mansion-hint-contract",
        [sys.executable, os.path.join(source, "checks", "mansion_hint_contract_check.py"), "--source", source,
         "--workspace", os.path.join(attempt, "hint-contract")], attempt)
    stages["mansion-restart-R6"] = run_logged("mansion-restart-R6",
        [sys.executable, os.path.join(source, "checks", "mansion_restart_check.py"), "--source", source,
         "--workspace", os.path.join(attempt, "restart-R6"), "--port", str(w.free_port())], attempt)
    return stages


# --------------------------------------------------------------------------- pipeline
def cmd_pipeline(args):
    ws = os.path.abspath(args.workspace)
    state = R.load_state(ws)
    source = os.path.join(ws, "source")
    if R.git(source, "status", "--porcelain"):
        w.say(R.git(source, "status", "--short"))
        w.fail("source has uncommitted changes. Review and commit them first; the pipeline builds commits only.")
    commit = R.git(source, "rev-parse", "HEAD")
    final = os.path.join(ws, f"pipeline-{commit}")
    if os.path.isfile(os.path.join(final, "result.json")):
        result = w.read_json(os.path.join(final, "result.json"))
        w.say(f"Reusing the passing pipeline for {commit}: image {result['image']}")
        return 0
    attempt = os.path.join(ws, f"p-{commit[:12]}.partial")
    shutil.rmtree(attempt, ignore_errors=True)
    os.makedirs(attempt)
    record = {"passed": False, "sourceCommit": commit, "releaseLabel": R.release_label(source), "started": R.now(),
              "stages": {}}

    def failed(stage, detail):
        n = len(glob.glob(final + "-failed-*")) + 1
        record.update(stage=stage, detail=detail, finished=R.now())
        w.write_json(os.path.join(attempt, "result.json"), record)
        os.replace(attempt, f"{final}-failed-{n}")
        w.say(f"FAIL pipeline at stage '{stage}': {detail}")
        w.say(f"failed evidence retained: {final}-failed-{n} (no success record was created)")
        return 1

    def gate(stages):
        record["stages"].update(stages)
        for name, res in stages.items():
            if res.get("exit", 0) != 0:
                return name
        return None

    # Stage A: Mansion rules and the hint-service contract (no build of the API needed).
    w.say("stage A: Mansion rules (U1-U25) and hint-service contract tests")
    bad = gate(rules_stages(source, attempt))
    if bad:
        return failed(bad, f"stage {bad} exited non-zero (see {record['stages'][bad]['log']})")

    # Stage C: Mansion HTTP (H1-H16, J7), hint contract on the API (J6), and R6 restart.
    w.say("stage C: Mansion HTTP tests, Mansion hint contract, Mansion restart (R6)")
    bad = gate(mansion_stages_after_build(source, attempt))
    if bad:
        return failed(bad, f"stage {bad} exited non-zero (see {record['stages'][bad].get('log', '')})")

    # Stage D: publish and image, exactly as the supplied pipeline does.
    context = os.path.join(os.path.dirname(w.short_build_dir()), "context")
    publish = os.path.join(context, "publish")
    os.makedirs(context, exist_ok=True)
    build = w.copy_source(source, w.short_build_dir())
    result = w.run(["dotnet", "publish", os.path.join(build, "Api", "Api.csproj"), "-c", "Release", "-o", publish],
                   log=os.path.join(attempt, "publish.log"), check=False)
    if result.returncode != 0:
        return failed("publish", "dotnet publish failed (see publish.log)")
    tag = f"{record['releaseLabel']}-{commit[:12]}"
    shutil.copy(os.path.join(source, "Containerfile"), os.path.join(context, "Containerfile"))
    if state["imageMode"] == "podman":
        image = f"localhost/academy-w5-api:{tag}"
        result = w.run(["podman", "build", "-t", image, "--label", f"org.opencontainers.image.revision={commit}",
                        "-f", os.path.join(context, "Containerfile"), context],
                       log=os.path.join(attempt, "image.log"), check=False)
        if result.returncode != 0:
            return failed("image", "podman build failed (see image.log)")
        image_id = w.run(["podman", "image", "inspect", image, "--format", "{{.Id}}"]).stdout.strip()
        revision = w.run(["podman", "image", "inspect", image, "--format",
                          '{{index .Labels "org.opencontainers.image.revision"}}']).stdout.strip()
        if revision != commit:
            return failed("image", f"OCI revision label {revision} does not match {commit}")
    else:
        image = f"local-archive/academy-w5-api:{tag}"
        archive = os.path.join(attempt, "image.tar.gz")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(publish, arcname="publish")
        with open(archive, "rb") as fh:
            image_id = "sha256:" + hashlib.sha256(fh.read()).hexdigest()
        record["archive"] = os.path.join(final, "image.tar.gz")

    record.update(passed=True, image=image, imageId=image_id, imageKind=state["imageMode"], finished=R.now())
    w.write_json(os.path.join(attempt, "result.json"), record)
    os.replace(attempt, final)
    w.say(f"PASS pipeline for source commit {commit}")
    w.say(f"image:   {image}")
    w.say(f"imageId: {image_id}")
    w.say(f"result:  {os.path.join(final, 'result.json')}")
    return 0


# --------------------------------------------------------------------------- mansion check
def run_mansion_check(ws, base):
    """Mansion functional check with its own retained session (retained-session-mansion.json)."""
    checks, evidence = {}, {"serviceUrl": base, "time": R.now(), "board": MANSION}
    retained_path = os.path.join(ws, "retained-session-mansion.json")
    _, headers, _ = w.http("GET", base + "/health")
    evidence["healthRelease"] = headers.get("X-Lab-Release")
    if os.path.isfile(retained_path):
        retained = w.read_json(retained_path)
        status, _, current = w.http("GET", f"{base}/api/sessions/{retained['sessionId']}")
        checks[f"prior mansion session {retained['sessionId']} equals the retained envelope"] = status == 200 and current == retained
    status, _, board = w.http("GET", f"{base}/api/boards/{MANSION}")
    checks["board document: 200 and 25 cells (5 by 5)"] = status == 200 and board.get("width") == 5 and board.get("height") == 5
    status, _, created = w.http("POST", base + "/api/sessions", {"boardId": MANSION})
    checks["create 201"] = status == 201
    sid = created["sessionId"] if isinstance(created, dict) else None
    status, _, east = w.http("POST", f"{base}/api/sessions/{sid}/actions", {"type": "move", "direction": "east"})
    st = (east or {}).get("state", {}) if isinstance(east, dict) else {}
    checks["East 200, x=1, y=4, 25 moves left"] = (status == 200 and st.get("position") == {"x": 1, "y": 4}
                                                   and st.get("movesRemaining") == 25)
    _, _, got = w.http("GET", f"{base}/api/sessions/{sid}")
    checks["GET agrees with East"] = got == east
    status, _, hint = w.http("POST", f"{base}/api/sessions/{sid}/hint", {})
    direction = (((hint or {}).get("hint") or {}).get("action") or {}).get("direction") if isinstance(hint, dict) else None
    checks[f"hint 200, direction is legal from (1,4) ({direction})"] = status == 200 and direction in ("north", "east", "west")
    _, _, after_hint = w.http("GET", f"{base}/api/sessions/{sid}")
    checks["hint did not change state"] = after_hint == east
    if not os.path.isfile(retained_path) and checks["GET agrees with East"]:
        w.write_json(retained_path, east)
        evidence["retainedForLaterChecks"] = sid
    evidence.update(checks={k: bool(v) for k, v in checks.items()}, newSession=sid, hint=hint)
    index = R.next_index(os.path.join(ws, "checks"), "mansion-check")
    path = os.path.join(ws, "checks", f"mansion-check-{index:03d}.json")
    w.write_json(path, evidence)
    w.say(f"health release: {evidence['healthRelease']}")
    for name, ok in checks.items():
        w.say(f"  {'ok  ' if ok else 'FAIL'} {name}")
    passed = all(checks.values())
    w.say(f"{'PASS' if passed else 'FAIL'} mansion functional check through {base} (record {path})")
    return 0 if passed else 1


def cmd_check(args):
    ws = os.path.abspath(args.workspace)
    R.load_state(ws)
    return run_mansion_check(ws, R.service_url(ws))


# --------------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["init", "pipeline", "select", "sync", "check", "stop"])
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--image")
    parser.add_argument("--from", dest="source_repo", help="init: Git repository to take the source from")
    parser.add_argument("--branch", help="init --from: branch whose committed tree is the source")
    parser.add_argument("--board", default=MANSION, choices=[MANSION])
    args = parser.parse_args()
    if args.command == "init":
        if args.source_repo:
            if not args.branch:
                w.fail("init --from needs --branch")
            args.source = args.source_repo
            return init_from(args)
        return R.cmd_init(args)  # the supplied default init, unchanged
    if args.command == "pipeline":
        return cmd_pipeline(args)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "sync":
        return mansion_sync(args)
    return {"select": R.cmd_select, "stop": R.cmd_stop}[args.command](args)


def mansion_sync(args):
    """Sync for the Haunted Mansion release: the supplied reconcile steps, then the Mansion check only.

    This is a port of the supplied release.cmd_sync steps (configuration revision, stop, reconcile, readiness,
    deployment record). The supplied function is not called because it ends with the retired reference check.
    Exit 0 only when the service is ready and the Mansion check passes.
    """
    ws = os.path.abspath(args.workspace)
    state = R.load_state(ws)
    config = os.path.join(ws, "configuration")
    revision = R.git(config, "rev-parse", "HEAD")
    want = R.desired(config)
    if want["app"].endswith(":unselected"):
        w.fail("no image selected yet: run release.py select --image <image from a passing result.json>")
    record = {"time": R.now(), "configurationRevision": revision, "selectedImage": want["app"],
              "migrationImage": want["migrate"], "pipelineImageId": (R.result_for(ws, want["app"]) or {}).get("imageId")}
    if os.environ.get("W5_GITOPS_REMOTE"):
        record["mode"] = "classroom Argo CD (facilitator-supplied)"
        base, runtime_id, record["argo"] = R.sync_classroom(ws, config, revision)
        record["storage"] = "hostPath /var/lib/academy-w5/data (retained)"
    else:
        record["mode"] = "LOCAL RECONCILE (not Argo CD): Recreate on this machine"
        os.makedirs(os.path.join(ws, "runtime"), exist_ok=True)
        R.stop_local(ws, state)  # Recreate: the old release stops before the new one starts; storage is kept
        if state["imageMode"] == "podman":
            base, runtime_id, record["storage"] = reconcile_podman(ws, state, want)
        else:
            base, runtime_id, record["storage"] = R.reconcile_archive(ws, state, want)
    record["serviceUrl"], record["runtimeImageId"] = base, runtime_id
    record["ready"] = bool(base) and w.wait_ready(base + "/health", 120)
    if record["ready"]:
        _, headers, _ = w.http("GET", base + "/health")
        record["healthRelease"] = headers.get("X-Lab-Release")
    index = R.next_index(os.path.join(ws, "deployments"), "deployment")
    path = os.path.join(ws, "deployments", f"deployment-{index:03d}.json")
    w.write_json(path, record)
    w.say(f"{record['mode']}")
    w.say(f"configuration revision {revision}; image {want['app']}")
    w.say(f"runtime image ID {runtime_id}; ready {record['ready']}; health release {record.get('healthRelease')}")
    w.say(f"deployment record: {path}")
    if not record["ready"]:
        w.say("FAIL not ready: retain these conditions, reselect the known-good image and sync again. "
              "Do not delete storage.")
        return 1
    w.say("== Haunted Mansion release check ==")
    return run_mansion_check(ws, base)


if __name__ == "__main__":
    sys.exit(main())
