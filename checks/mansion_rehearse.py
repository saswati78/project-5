#!/usr/bin/env python3
"""P5-owned Haunted Mansion rehearsal (R2). Runs one hint mode end to end.

    python3 checks/mansion_rehearse.py --hint-mode success|validation|timeout --workspace NEW_DIR

It reuses the supplied run.py Stack (build, migrate, hint server, API) and the supplied w5lib helpers,
imported read-only. The supplied package (run.py, release.py, w5lib.py) is not modified.
Steps, in order (all must pass):
  1. Tests.Mansion HTTP suite (H1-H16, J7) against the API.
  2. One hint on a new mansion session: source matches the mode, direction is permitted, state unchanged.
  3. Browser checks checks/browser/mansion.mjs (B1-B15, B9, B9b-B9d) in Chromium, with the mode.
  4. Restart the API on the same database; the stored envelope equals the envelope before the restart.
Writes NEW_DIR/rehearsal-mansion.json. The summary is copied to evidence/mansion-r2/<mode>/ by the caller.
"""
import argparse
import datetime
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)  # the branch working tree (the repository root)
PACKAGE = os.path.normpath(os.path.join(SOURCE, "..", "..", "..", "assets", "integrated-release"))

sys.dont_write_bytecode = True
sys.path.insert(0, PACKAGE)
import run as R  # noqa: E402  (supplied, unchanged)
import w5lib as w  # noqa: E402  (supplied, unchanged)

EXPECTED_SOURCE = {"success": "model", "validation": "fallback", "timeout": "fallback"}


def last_line(text, prefixes=("PASS", "FAIL")):
    for line in reversed(text.splitlines()):
        if line.startswith(prefixes):
            return line.strip()
    return ""


def git_commit(path):
    return subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hint-mode", required=True, choices=["success", "validation", "timeout"])
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--source", default=SOURCE)
    args = parser.parse_args()
    mode = args.hint_mode
    ws = w.new_workspace(args.workspace)
    stack_args = argparse.Namespace(source=args.source, hint_mode=mode, workspace=ws, port=None)
    summary = {"hintMode": mode, "workspace": ws, "source": args.source,
               "sourceCommit": git_commit(args.source), "started": datetime.datetime.now().isoformat(timespec="seconds")}

    with w.Processes() as procs:
        stack = R.Stack(stack_args, ws, procs)
        stack.prepare()
        stack.start_hint()
        stack.start_api()
        base = stack.base

        # 1. Mansion HTTP suite (supplied test project in the built source; the test runner is unchanged).
        dll = os.path.join(stack.src, "Tests.Mansion", "bin", "Release", "net10.0", "Tests.Mansion.dll")
        http = subprocess.run(["dotnet", dll], env=dict(os.environ, BASE_URL=base, TRAINING_FAILURES="1"),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        with open(os.path.join(ws, "tests-mansion.log"), "w", encoding="utf-8") as fh:
            fh.write(http.stdout + http.stderr + f"\nexit {http.returncode}\n")
        summary["mansionHttp"] = {"exit": http.returncode, "summary": last_line(http.stdout)}

        # 2. One hint on a mansion session. The state must not change; the source must match the mode.
        status, _, created = w.http("POST", base + "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})  # classic: east is the only legal start move
        sid = created["sessionId"]
        _, _, before = w.http("GET", f"{base}/api/sessions/{sid}")
        hint_status, _, hint = w.http("POST", f"{base}/api/sessions/{sid}/hint", {})
        _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
        direction = (hint.get("hint") or {}).get("action", {}).get("direction") if isinstance(hint, dict) else None
        summary["hint"] = {
            "sessionId": sid, "httpStatus": hint_status, "source": hint.get("source"), "direction": direction,
            "requestId": hint.get("requestId"), "expectedSource": EXPECTED_SOURCE[mode],
            "sourceAsExpected": hint.get("source") == EXPECTED_SOURCE[mode],
            "directionIsPermittedAtStart": direction == "east",
            "stateUnchanged": before == after,
        }

        # 3. Browser checks (Chromium, Playwright, from the repository's checks/browser package).
        node = subprocess.run(["node", "mansion.mjs", base, mode], cwd=os.path.join(args.source, "checks", "browser"),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        with open(os.path.join(ws, "browser-mansion.log"), "w", encoding="utf-8") as fh:
            fh.write(node.stdout + node.stderr + f"\nexit {node.returncode}\n")
        summary["browser"] = {"exit": node.returncode, "summary": last_line(node.stdout)}

        # 4. Restart on the same database; the stored envelope must be identical.
        stack.restart_api()
        _, _, reloaded = w.http("GET", f"{base}/api/sessions/{sid}")
        summary["retainedAfterRestart"] = reloaded == after

    checks = {
        "mansion HTTP suite exit 0": summary["mansionHttp"]["exit"] == 0,
        "hint source as expected for the mode": summary["hint"]["sourceAsExpected"],
        "hint direction permitted at start": summary["hint"]["directionIsPermittedAtStart"],
        "hint did not change state": summary["hint"]["stateUnchanged"],
        "browser checks exit 0": summary["browser"]["exit"] == 0,
        "stored envelope equal after restart": summary["retainedAfterRestart"],
    }
    for name, ok in checks.items():
        print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    passed = all(checks.values())
    summary["checks"] = checks
    summary["passed"] = passed
    w.write_json(os.path.join(ws, "rehearsal-mansion.json"), summary)
    print(f"{'PASS' if passed else 'FAIL'} mansion rehearsal, hint mode {mode}; summary {ws}/rehearsal-mansion.json")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
