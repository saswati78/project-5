#!/usr/bin/env python3
"""P5-owned Haunted Mansion telemetry check (R5). Needs Podman; no local mock counts as evidence.

    python3 checks/mansion_telemetry.py --workspace NEW_DIR

It reuses the supplied run.py functions (Stack, start_observability, grafana_query) and collector.py,
imported read-only. Only the Loki and Grafana containers it starts (own pod, named from the workspace)
are removed; existing pods are not touched.
Steps:
  1. Start the collector bridge, Loki and Grafana (own pod), then the Mansion API built from this
     source, with COLLECTOR_URL set.
  2. One accepted mansion move, with request ID r5-acc-*.
  3. One mansion move with X-Training-Failure: after-write, with request ID r5-fail-*. Expect 500 SAVE_FAILED.
  4. GET the session: the stored state must equal the state confirmed by step 2.
  5. Query Grafana/Loki for both request IDs. The failed record: status 500, outcome rejected, traceId
     present. The accepted record: status 200, outcome accepted.
"""
import argparse
import json
import os
import secrets
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)
PACKAGE = os.path.normpath(os.path.join(SOURCE, "..", "..", "..", "assets", "integrated-release"))

sys.dont_write_bytecode = True
sys.path.insert(0, PACKAGE)
import run as R  # noqa: E402  (supplied, unchanged)
import w5lib as w  # noqa: E402  (supplied, unchanged)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--source", default=SOURCE)
    args = parser.parse_args()
    ws = w.new_workspace(args.workspace)
    spans = os.path.join(ws, "action-spans.jsonl")
    evidence = {"workspace": ws, "source": args.source, "boardId": "mansion-5x5"}
    stack_args = argparse.Namespace(source=args.source, hint_mode="success", workspace=ws, port=None)

    if not R.podman_ok():
        print("FAIL podman is not available: this check needs its own Loki and Grafana containers.")
        return 1

    with w.Processes() as procs:
        obs = R.start_observability(ws, procs)
        if obs is None:
            print("FAIL could not start Loki and Grafana (see containers.log); no mock is accepted as evidence.")
            return 1
        try:
            collector_port = w.free_port()
            cmd = [sys.executable, os.path.join(w.PACKAGE, "collector", "collector.py"), "--port", str(collector_port),
                   "--out", spans, "--loki", obs["loki"]]
            proc = procs.start("collector", cmd, cwd=ws, env=dict(os.environ), log_path=os.path.join(ws, "collector.log"))
            if not w.wait_ready(f"http://127.0.0.1:{collector_port}/healthz", 20, proc):
                print("FAIL collector bridge did not start")
                return 1
            stack = R.Stack(stack_args, ws, procs,
                            extra_env={"COLLECTOR_URL": f"http://127.0.0.1:{collector_port}/v1/action-spans"})
            stack.prepare()
            stack.start_hint()
            stack.start_api()
            base = stack.base

            _, _, created = w.http("POST", base + "/api/sessions", {"boardId": "mansion-5x5", "layout": "classic"})
            sid = created["sessionId"]
            acc_id = "r5-acc-" + secrets.token_hex(6)
            fail_id = "r5-fail-" + secrets.token_hex(6)

            acc_status, acc_headers, acc_body = w.http("POST", f"{base}/api/sessions/{sid}/actions",
                                                       {"type": "move", "direction": "east"},
                                                       headers={"X-Request-Id": acc_id})
            confirmed = acc_body.get("state") if isinstance(acc_body, dict) else None
            fail_status, _, fail_body = w.http("POST", f"{base}/api/sessions/{sid}/actions",
                                               {"type": "move", "direction": "east"},
                                               headers={"X-Request-Id": fail_id, "X-Training-Failure": "after-write"})
            _, _, after = w.http("GET", f"{base}/api/sessions/{sid}")
            stored = after.get("state") if isinstance(after, dict) else None
            evidence["accepted"] = {"requestId": acc_id, "httpStatus": acc_status,
                                    "echoedRequestId": acc_headers.get("X-Request-Id"),
                                    "stateAfter": confirmed}
            evidence["failed"] = {"requestId": fail_id, "httpStatus": fail_status,
                                  "code": fail_body.get("code") if isinstance(fail_body, dict) else None,
                                  "bodyRequestId": fail_body.get("requestId") if isinstance(fail_body, dict) else None}
            evidence["storedAfterFailure"] = stored

            query = {}
            found = {}
            for rid in (acc_id, fail_id):
                records = []
                for _ in range(30):  # Loki needs a moment to make pushed lines queryable
                    query[rid] = R.grafana_query(obs, rid)
                    records = [r for r in query[rid]["records"] if r.get("requestId") == rid]
                    if records:
                        break
                    time.sleep(1)
                found[rid] = records[0] if records else {}
            evidence["grafana"] = {"accepted": found[acc_id], "failed": found[fail_id],
                                   "queryMode": "grafana-datasource"}
            w.write_json(os.path.join(ws, "grafana-queries.json"), query)

            checks = {
                "accepted action: HTTP 200": acc_status == 200,
                "accepted action echoes its request ID": acc_headers.get("X-Request-Id") == acc_id,
                "failed action: HTTP 500 SAVE_FAILED": fail_status == 500 and evidence["failed"]["code"] == "SAVE_FAILED",
                "failed action: response requestId matches": evidence["failed"]["bodyRequestId"] == fail_id,
                "Grafana: accepted record found": bool(found[acc_id]),
                "Grafana: accepted record status 200, outcome accepted":
                    found[acc_id].get("status") == 200 and found[acc_id].get("outcome") == "accepted",
                "Grafana: failed record found": bool(found[fail_id]),
                "Grafana: failed record status 500": found[fail_id].get("status") == 500,
                "Grafana: failed record outcome rejected": found[fail_id].get("outcome") == "rejected",
                "Grafana: failed record has traceId": bool(found[fail_id].get("traceId")),
                "stored state after failure equals last confirmed state": stored is not None and stored == confirmed,
            }
            for name, ok in checks.items():
                print(f"  {'ok  ' if ok else 'FAIL'} {name}")
            passed = all(checks.values())
            evidence["checks"] = checks
            evidence["passed"] = passed
            evidence["grafanaDashboardHint"] = f"{obs['grafana']}/d/academy-w5-hints?var-request_id={fail_id}"
            w.write_json(os.path.join(ws, "telemetry-mansion.json"), evidence)
            print(f"{'PASS' if passed else 'FAIL'} mansion telemetry; summary {ws}/telemetry-mansion.json")
            return 0 if passed else 1
        finally:
            subprocess.run(["podman", "pod", "rm", "-f", obs["pod"]], capture_output=True)
            print(f"removed own containers (pod {obs['pod']})")


if __name__ == "__main__":
    sys.exit(main())
