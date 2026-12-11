#!/usr/bin/env python3
"""P5 owned driver: starts the API (and the hint server unless the scenario needs it stopped), then runs
checks/browser/p5-browser-checks.mjs against it with the supplied Chromium/Playwright install.

    python3 run_browser_checks.py --source SRC --workspace NEW_DIR --scenario completion|reload|reload-missing|hint-unavailable|layout

Scenario hint modes: completion and reload use a running hint server (success mode); hint-unavailable
starts the API with HINT_URL pointing at a port where nothing listens (a stopped hint process).
The workspace must be new so earlier evidence is preserved.
"""
import argparse
import os
import subprocess
import sys

sys.dont_write_bytecode = True
PACKAGE = "/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
sys.path.insert(0, PACKAGE)
import w5lib as w  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "browser", "p5-browser-checks.mjs")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--scenario", required=True, choices=["completion", "reload", "reload-missing", "hint-unavailable", "layout"])
    args = ap.parse_args()
    ws = w.new_workspace(args.workspace)
    src = os.path.abspath(args.source)
    db = os.path.join(ws, "data", "game.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    build_dir = w.short_build_dir()
    w.copy_source(src, build_dir)
    w.build(build_dir, os.path.join(ws, "build.log"))
    env = dict(os.environ, STORE="sqlite", GAME_DB=db)
    w.run(["dotnet", w.api_dll(build_dir), "--migrate"], cwd=os.path.join(build_dir, "Api"), env=env,
          log=os.path.join(ws, "migrate.log"))
    base_port = w.free_port()
    base = f"http://127.0.0.1:{base_port}"
    with w.Processes() as procs:
        if args.scenario == "hint-unavailable":
            hint_url = f"http://127.0.0.1:{w.free_port()}"  # nothing listens: the hint process is stopped
        else:
            hint_port = w.free_port()
            hint_url = f"http://127.0.0.1:{hint_port}"
            hint_env = dict(os.environ, HINT_PORT=str(hint_port), HINT_MODE="success")
            hint = procs.start("hint", ["node", os.path.join(build_dir, "hint-server", "server.mjs")],
                               cwd=build_dir, env=hint_env, log_path=os.path.join(ws, "hint.log"))
            if not w.wait_ready(hint_url + "/healthz", 30, hint):
                w.fail(f"hint server did not start (see {ws}/hint.log)")
        api_env = dict(env, TRAINING_FAILURES="1", HINT_URL=hint_url, LAB_ENV="local-rehearsal")
        api = procs.start("api", ["dotnet", w.api_dll(build_dir), "--urls", base],
                          cwd=os.path.join(build_dir, "Api"), env=api_env, log_path=os.path.join(ws, "api.log"))
        if not w.wait_ready(base + "/health", 90, api):
            w.fail(f"API did not become ready (see {ws}/api.log)")
        result = subprocess.run(["node", CHECKER, base, args.scenario], capture_output=True, text=True,
                                encoding="utf-8", errors="replace",
                                env=dict(os.environ, W5_BROWSER_DIR=os.path.join(PACKAGE, "browser")))
        with open(os.path.join(ws, f"browser-{args.scenario}.log"), "w", encoding="utf-8") as fh:
            fh.write(result.stdout + result.stderr + f"\nexit {result.returncode}\n")
        print(result.stdout.rstrip())
        if result.stderr.strip():
            print(result.stderr.rstrip())
    w.say(f"{'PASS' if result.returncode == 0 else 'FAIL'} browser scenario {args.scenario} (exit {result.returncode}); workspace {ws}")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
