# Command execution log (P5)

Written for: the reviewer, to repeat or check each step. Commands are shown as run. Exit codes are the actual
shell exit codes. `W` = `assets/integrated-release`, `P5` = `projects/p5`, `SRC` = `P5/source`.
Environment: `W5_PACKAGE` = `W`; `W5_ATTEMPT` / workspaces are new directories under `P5/work/` (evidence is never reused).

## Phase 1: inspection and baseline

| # | Command | Exit | Result / note |
|---|---|---|---|
| 1 | `find` / `cat` of `P5/README.md`, `P5/starter/*.md`, `W/README.md`, `labs/w5-10/README.md`, `W/run.py`, `W/release.py`, `W/w5lib.py` | 0 | Inspection only |
| 2 | `git status` in the project root | 128 | Not a git repository. A working copy with its own git history was created under `P5/source` (see §Git) |
| 3 | `python3 W/prepare.py 10 P5/work/attempt-01-baseline/project` | 0 | Copied the complete W5.10 checkpoint (supplied, unchanged) |
| 4 | `python3 W/run.py test --source <attempt-01 project> --workspace <attempt-01 project-http>` | 0 | HTTP runner PASS (baseline) |
| 5 | `cd W/browser && npm ci` | 0 | Installed Playwright 1.61.0 in the supplied browser folder (`node_modules` is gitignored). Facilitator step |
| 6 | `npx playwright install chromium` (in `W/browser`) | 0 | Chromium downloaded |
| 7 | `python3 W/run.py rehearse --source <attempt-01 project> --workspace <attempt-01 rehearse-success> --hint-mode success` | 0 | Baseline rehearsal: HTTP, hint, browser (10 browser checks), restart all PASS |

## Phase 2–3: observations before implementation (supplied source)

| # | Command | Exit | Result |
|---|---|---|---|
| 8 | `python3 P5/checks/hint_failure_check.py --source P5/work/attempt-01-baseline/project --workspace <obs-01-hint-before-final>` | 1 | 10/16 (malformed and wrong-shape 500; bad-envelope 200). Saved to `evidence/01-before-observations/hint-failure-BEFORE-supplied-source.log` |
| 9 | `python3 P5/checks/run_browser_checks.py --source …/attempt-01-baseline/project --workspace <obs-02-browser-completion-before> --scenario completion` | 1 | 5/8 (no completion message; move buttons enabled) |
| 10 | … `--scenario reload` (same source) | 1 | 0/3 (session lost after refresh) |
| 11 | … `--scenario hint-unavailable` (same source) | 0 | 5/5 (already correct; unchanged) |
| 12 | … `--scenario layout` (same source) | 0 | 3/3 (guard; already correct) |

## Phase 3: implementation (commits in `P5/source`)

| # | Command | Exit | Result |
|---|---|---|---|
| 13 | Edits to `Api/HintClient.cs` (envelope check and `JsonException` handling); commit `dff0c25` | n/a | |
| 14 | Edits to `Tests/Program.cs` (win/loss block), `Api/wwwroot/{app.js,index.html,styles.css}`; commit `5b77dc5` | n/a | |
| 15 | `cd P5/source && dotnet build Academy.slnx -c Release -warnaserror` | 0 | Build succeeded, 0 warnings, 0 errors |

## Phase 4: verification after implementation

| # | Command | Exit | Result |
|---|---|---|---|
| 16 | `dotnet test Rules.Tests/Rules.Tests.csproj -c Release` (in `P5/source`) | 0 | Passed 14/14 |
| 17 | `python3 W/run.py test --source P5/source --workspace <attempt-02-after/http>` | 0 | 53 `ok` lines, PASS |
| 18 | `python3 P5/checks/hint_failure_check.py --source P5/source --workspace <attempt-02-after/hint>` | 0 | 16/16 |
| 19 | `python3 P5/checks/run_browser_checks.py … --scenario {completion,reload,hint-unavailable,layout}` | 0 (each) | 8/8, 3/3, 5/5, 3/3 |
| 20 | `python3 W/run.py rehearse --source P5/source --workspace <…> --hint-mode {success,validation,timeout}` | 0 (each) | All PASS; `browserPassed: true`; `retainedAfterRestart: true`; `liveModel: false` |

Two failures occurred during this phase and were fixed (both recorded):

- `P5/checks/restart_check.py`, first run: a harness defect. `/health` returns plain text (`Healthy`) and the helper parsed JSON. Fixed by accepting text. No application change.
- Background telemetry start: a shell redirection error (`echo $! > …` evaluated in a different directory). The telemetry process itself was unaffected and was confirmed by its logs.

## Phase 4b: final verification on committed HEAD `486d86a`

Script: `P5/checks/final_verification.sh`. Output: `evidence/final-20261211-0510/`.

| Step | Exit |
|---|---|
| `dotnet build -warnaserror` | 0 |
| `dotnet test Rules.Tests` | 0 (14/14) |
| `run.py test` | 0 (53 ok) |
| `hint_failure_check.py` | 0 (16/16) |
| browser `completion` | 0 (8/8) |
| browser `reload` | 0 (3/3) |
| browser `hint-unavailable` | 0 (5/5) |
| browser `layout` | 0 (3/3) |
| `run.py rehearse --hint-mode success` | 0 |
| `run.py rehearse --hint-mode validation` | 0 |
| `run.py rehearse --hint-mode timeout` | 0 |
| browser `reload-missing` (added later, same HEAD; run separately) | 0 (4/4) |

## Phase 5: release (Podman, local reconcile)

Release workspaces: `P5/work/release-01` (superseded) and `P5/work/release-02` (final). Logs: `evidence/03-release/`.

| # | Command | Exit | Result |
|---|---|---|---|
| 21 | `python3 W/release.py init --workspace P5/work/release-02` | 0 | Source and configuration repos created (supplied source) |
| 22 | `python3 W/release.py pipeline --workspace P5/work/release-02` | 0 | known-good image `localhost/academy-w5-api:known-good-6ec2de92c9ca`, imageId `ab663964…` |
| 23 | `python3 W/release.py select --workspace … --image localhost/academy-w5-api:known-good-6ec2de92c9ca` | 0 | Config commit `4bab8309…` (first selection pins migration init to known-good) |
| 24 | `python3 W/release.py sync --workspace …` | 0 | LOCAL RECONCILE (not Argo CD); ready; `X-Lab-Release: known-good`; check PASS |
| 25 | Copy the six changed files from `P5/source` into `release-02/source`; `git commit` | 0 | Release source content identical to `P5/source` HEAD (`diff -rq` empty) |
| 26 | `release.py pipeline …` | 0 | candidate image `localhost/academy-w5-api:p5-candidate-5c62ad2ad510`, imageId `650af900…` |
| 27 | `release.py select … --image <candidate>` | 0 | Config `d48011ca…` |
| 28 | `release.py sync …` | 0 | `X-Lab-Release: p5-candidate`; check PASS (retained session from step 24 equal) |
| 29 | `release.py select … --image <known-good>` (recovery) | 0 | Config `6266520b…` |
| 30 | `release.py sync …` (recovery) | 0 | `X-Lab-Release: known-good`; prior session equals retained envelope: `true`; check PASS |
| 31 | `release.py select … --image <candidate>` (return) | 0 | Config `49814b6e…` |
| 32 | `release.py sync …` (return) | 0 | `X-Lab-Release: p5-candidate`; check PASS. Left running at `http://127.0.0.1:39521` |

Superseded attempt `release-01`: `init`, `pipeline` (known-good), copy and commit, `pipeline` (candidate), `select` (candidate first, which pinned the migration init to the candidate), `sync`, `select` (known-good), `sync`: all exit 0, but the migration pin was wrong for the documented order. Kept for transparency. Stopped with `release.py stop --workspace P5/work/release-01` (exit 0).

Deployed-candidate checks: `curl` sample capture (`evidence/samples/deployed-candidate-api-samples.txt`), and
`checks/browser/p5-screenshots.mjs http://127.0.0.1:39521 evidence/screenshots-candidate` (exit 0, prints
`win message`, `status: won score: 10`, `enabled move buttons after win: 0`, `after refresh, session ID restored: true`).

## Phase 6: telemetry and restart

| # | Command | Exit | Result |
|---|---|---|---|
| 33 | `python3 W/run.py telemetry --workspace P5/work/telemetry-01 --source P5/source` (background; no `--no-wait`) | stopped by SIGTERM (n/a) | `accepted action: 200`; `injected failure: 500 SAVE_FAILED`; requestId `req-0c1b4ee670ad`; all five checks ok; `PASS request-filtered data-source check` |
| 34 | `node P5/checks/browser/p5-grafana-screenshot.mjs <dashboard URL> evidence/grafana/…png` | 0 | Dashboard shows the record (status 500, outcome rejected, span status Error) |
| 35 | `kill -TERM <own telemetry pid>` | n/a | Pod `academy-w5-tel-4c0e393e` removed by the command's own cleanup |
| 36 | `python3 P5/checks/restart_check.py --source P5/source --workspace P5/work/restart-02 --port 5072` | 0 | 11/11 checks PASS. First attempt (`restart-01`) failed on a harness JSON-parse defect and left an orphan serve process, which I stopped (PID check); not used as evidence |

## Git and identities

| Item | Value |
|---|---|
| Working copy (`P5/source`) | Git repository created here (not supplied). Commits: `aed488b` supplied checkpoint; `dff0c25` hint contract; `5b77dc5` completion/reload/layout/tests; `486d86a` candidate label. Clean. No remote, nothing pushed |
| Release source (`release-02/source`) | HEAD `5c62ad2`; contents identical to `486d86a` |
| Release configuration (`release-02/configuration`) | HEAD `49814b6` |

Commit messages end with `Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>` (per the session's attribution rule). Identity used: `P5 working copy <p5-working-copy@localhost>`. No real learner identity was supplied, so none was used.

## Not run (and why)

- Classroom GitOps/Argo CD sync and any Kubernetes call: not configured (`W5_GITOPS_REMOTE`, `W5_ARGOCD_APP`, `W5_SERVICE_URL` unset). Not attempted, and no cluster was touched.
- Live model: not used and not required (`liveModel: false`).
- Independent review and human hint judgements: require a second learner and a person. Not performed.
