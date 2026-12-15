# Evidence index: Haunted Mansion Mystery (5×5)

Written for: the instructor and reviewers checking the submission.
Paths are relative to this folder (`source/evidence/`). Final report: [../docs/FINAL-ACCEPTANCE-REPORT.md](../docs/FINAL-ACCEPTANCE-REPORT.md).

Three folders. **Only `mansion-only/` supports Mansion acceptance claims.**

| Folder | Holds | Use |
|---|---|---|
| [mansion-only/](mansion-only/) | Results for the current Mansion-only code (HEAD `9ff5455` plus the uncommitted generated-board changes) | Active evidence. Folder guide: [mansion-only/README.md](mansion-only/README.md) |
| [pre-migration-mansion/](pre-migration-mansion/) | Mansion runs before the 3×3 code was removed | HISTORICAL. Not used for any current status |
| (legacy 3×3 record, removed 2026-12-14) | Legacy 3×3 Treasure Hunt results | LEGACY 3×3. Excluded from Mansion acceptance |

## Status words

PASS, FAIL, NOT RUN, NOT CAPTURED, PENDING HUMAN ACTION, PENDING FACILITATOR APPROVAL, HISTORICAL (defined in the final report).

## Ground rules for this index

- All runs below are **local runtime runs** on this machine, unless a row says otherwise.
- Sample lines are copied from the raw logs linked in the same row. Each log is in the evidence folder.
- The "Exit" column is the exit code recorded in [status.txt](mansion-only/final-verification-20261214/status.txt).
- Anything a learner must do (judgements, reviews, demonstrations) is marked PENDING HUMAN ACTION. No one has been filled in on anyone's behalf.

## Two kinds of board in the tests

- **Generated board** (the default; each New game is a new arrangement): rules generator tests G1–G9, HTTP tests H17–H24, browser tests B16–B17, the 25-board verifier, and the screenshot package's generated-board images.
- **Classic board** (`layout: "classic"`, the approved fixed layout, kept for compatibility): scripted routes H1–H16 and J7, browser tests B1–B15, the classic screenshots, the official route in the gameplay screenshots, and the legacy-row check.

## Criteria: current pass (2026-12-14)

Source of each row: the run of 2026-12-14. The status file and all logs are in [mansion-only/final-verification-20261214/](mansion-only/final-verification-20261214/). Scratch databases and workspaces are in `projects/p5/work/e2e-20261214/` (outside the repository).

| # | Acceptance criterion | Exact command(s) | Exit | Sample response / key lines | Evidence path | Limitations |
|---|---|---|---|---|---|---|
| 1 | Release build, 4 projects | `dotnet build <project> -c Release -o <scratch folder>` for Rules, Api, Tests.Mansion, Rules.Mansion.Tests | 0, 0, 0, 0 | `0 Warning(s)`, `0 Error(s)` (raw build log; same for each project) | [mansion-only/final-verification-20261214/build-Rules.log](mansion-only/final-verification-20261214/build-Rules.log), [build-Api.log](mansion-only/final-verification-20261214/build-Api.log), [build-Tests.Mansion.log](mansion-only/final-verification-20261214/build-Tests.Mansion.log), [build-Rules.Mansion.Tests.log](mansion-only/final-verification-20261214/build-Rules.Mansion.Tests.log) | Built to a separate folder so the running game's binary was not replaced. Its checksum was checked before and after (unchanged) |
| 2 | Rules and generator: G1–G9 (and U1–U25 inside the same project) | `dotnet test Rules.Mansion.Tests/Rules.Mansion.Tests.csproj -c Release` | 0 | `Passed!  - Failed: 0, Passed: 34, Skipped: 0, Total: 34` | [mansion-only/final-verification-20261214/rules-tests.log](mansion-only/final-verification-20261214/rules-tests.log) | Unit tests of the rules and generator, not a play-through |
| 3 | 25 chained random boards: each differs from the last; start (0,4); all objects present; no overlaps; not on walls; in bounds; solvable within 26 moves with ghost penalties; no impossible board accepted | `python3 verify_api.py http://127.0.0.1:5960 api-verifier.json` (script in [result-files/verifier-scripts/](mansion-only/final-verification-20261214/result-files/verifier-scripts/)) | 0 | `generated 25 boards; min route cost 14, max 22; distinct layouts 25` and `TOTAL distinct checks: 184  PASS 184  FAIL 0` | [api-verifier.log](mansion-only/final-verification-20261214/api-verifier.log), [api-verifier.json](mansion-only/final-verification-20261214/api-verifier.json) | Verifier model written from the documented rules, not from the C# code. Route band 14–22 is a design choice, not playtested. 1286 raw assertions |
| 4 | HTTP API: H1–H24 and J7 (create, get, valid and invalid actions, errors, restart, hints) | `BASE_URL=http://127.0.0.1:5960 TRAINING_FAILURES=1 dotnet run --project Tests.Mansion -c Release` | 0 | `PASS 25  FAIL 0  SKIP 0  (total 25)` | [http-suite.log](mansion-only/final-verification-20261214/http-suite.log) | Scratch API on port 5960 with its own database |
| 5 | Real-click browser behaviour (43 checks): board, New game, moves, scores, win and loss panels, refresh, load, hints, refusals | `node verify_browser.mjs http://127.0.0.1:5960 browser-verifier.json` (script in [result-files/verifier-scripts/](mansion-only/final-verification-20261214/result-files/verifier-scripts/)) | 0 | `browser checks: 43/43 passed`; `refused moves (HTTP 409, expected in this run): 2` | [browser-verifier.log](mansion-only/final-verification-20261214/browser-verifier.log), [browser-verifier.json](mansion-only/final-verification-20261214/browser-verifier.json) | Headless Chromium only. The two 409 console messages are the deliberately refused moves |
| 6 | Browser suite: B1–B17 | `node checks/browser/mansion.mjs http://127.0.0.1:5960 success` | 0 | `PASS 20  FAIL 0  (total 20)` | [browser-suite.log](mansion-only/final-verification-20261214/browser-suite.log) | Some plan wording differs from the page (report section 18, item 1) |
| 7 | Screenshot package: 24 genuine page screenshots with expected and actual values | `node checks/browser/mansion-evidence-capture.mjs http://127.0.0.1:5980 evidence/mansion-only/screenshots/current-20261214` | 0 | `screenshots: 24; expectations failed: 0`; `console: 4 expected 409 (refused moves), 0 unexpected` | [screenshots/current-20261214/](mansion-only/screenshots/current-20261214/) (manifest: `screenshot-manifest.json`; log: `capture-run.log`) | Separate instance on port 5980 with a scratch database. No generated-board win, locked-door or loss screenshot. See [SCREENSHOT-INDEX](mansion-only/SCREENSHOT-INDEX.md) |
| 8 | Hint service contract | `npm test` in `hint-server/` | 0 | `# pass 25`, `# fail 0` | [hint-service-tests.log](mansion-only/final-verification-20261214/hint-service-tests.log) | The `success` mode is a deterministic simulation, not a real model. It only chooses among legal moves |
| 9 | Hints, three modes: success (model), validation and timeout (fallback); the hint never changes state | `python3 checks/mansion_rehearse.py --hint-mode success` (and `validation`, `timeout`) | 0, 0, 0 | `passed: True` in each rehearsal JSON; hint source `model`, `fallback`, `fallback` | [result-files/rehearsal-success/](mansion-only/final-verification-20261214/result-files/rehearsal-success/), [rehearsal-validation/](mansion-only/final-verification-20261214/result-files/rehearsal-validation/), [rehearsal-timeout/](mansion-only/final-verification-20261214/result-files/rehearsal-timeout/) | Simulated hints only. Usefulness of the hints is a human judgement (see below) |
| 10 | Hint service down or malformed reply: J4, J5 (API and browser) | `python3 checks/mansion_hint_failure_check.py --source <source> --workspace <new dir>` | 0 | `PASS mansion hint failure checks (39/39)` | [hint-failure.log](mansion-only/final-verification-20261214/hint-failure.log) | — |
| 11 | Hint envelope contract: J6 | `(cd checks && python3 mansion_hint_contract_check.py ...)` | 0 | `PASS mansion hint contract checks (13/13)` | [hint-contract.log](mansion-only/final-verification-20261214/hint-contract.log) | — |
| 12 | Sessions stored before per-session boards still load; a new generated game works on the same database: L1 | `python3 checks/mansion_legacy_row_check.py --source <source> --workspace <new dir>` | 0 | `ok   a new generated game on the same database -> 201`; `PASS 9  FAIL 0` | [legacy-row.log](mansion-only/final-verification-20261214/legacy-row.log) | — |
| 13 | Retired rows: stored `reference` row gives 410 and is not changed; a retired `previousSessionId` does not block a new game | `python3 checks/mansion_retired_row_check.py --source <source> --workspace <new dir>` | 0 | `legacy row unchanged after every request (raw bytes equal)`; `PASS mansion retired-row checks (11/11)` | [retired-row.log](mansion-only/final-verification-20261214/retired-row.log) | — |
| 14 | Schema unchanged: P4 | `python3 checks/mansion_schema_check.py --source <source> --workspace <new dir> --base main` | 0 | `PASS mansion schema checks (11/11)` | [schema.log](mansion-only/final-verification-20261214/schema.log) | — |
| 15 | Restart keeps the session: P3, R6 | `python3 checks/mansion_restart_check.py --source <source> --workspace <new dir> --port 5072` | 0 | `ok   stopping serve (SIGTERM) closes the port`; `PASS mansion restart check (16/16)` | [restart.log](mansion-only/final-verification-20261214/restart.log) | Automated stop and start. A manual Ctrl+C and restart by a learner is not recorded |
| 16 | Failed action is recorded and the stored state is unchanged: P5, R5 (from source) | `python3 checks/mansion_telemetry.py --workspace <new dir>` | 0 | `ok   Grafana: failed record has traceId`; `ok   stored state after failure equals last confirmed state`; `PASS mansion telemetry` | [telemetry-r5.log](mansion-only/final-verification-20261214/telemetry-r5.log) | Runs from source with its own collector and removes it afterwards. **No person opened a Grafana dashboard.** Container-level telemetry: NOT RUN |
| 17 | Rollback to a known-good image; stored data readable: R7 | — | — | — | — | **NOT RUN.** It exports the retained data volume, which is excluded by the constraints this pass. The last drill (2026-12-11) changed only the release label. See [r7-rollback/](mansion-only/r7-rollback/) |
| 18 | Container telemetry, release container | — | — | — | — | **NOT RUN** |
| 19 | Classroom integration: Argo CD, Git remote, classroom Service | — | — | — | — | **NOT RUN.** Requires facilitator-supplied remote and cluster |

## Learner-recorded judgements (PENDING HUMAN ACTION)

The hint shown below is from the screenshot package (session `011d3d74…`, start tile). The learner must judge it and record the answers. Nothing has been filled in here.

| # | Position, moves left | Hint given (as shown) | Fits the situation? | Permitted (legal)? | Relevant to the goal? | Comment |
|---|---|---|---|---|---|---|
| 1 | (0,4), 26 moves | "Try east: Simulated model: east moves you closer to the key." (screenshot [17-hint-service-response.png](mansion-only/screenshots/current-20261214/hint-service/17-hint-service-response.png)) | _learner_ | _learner_ | _learner_ | _learner_ |
| 2 | _learner to choose_ | _learner to copy from a screenshot_ | _learner_ | _learner_ | _learner_ | _learner_ |
| 3 | _learner to choose_ | _learner to copy from a screenshot_ | _learner_ | _learner_ | _learner_ | _learner_ |

## Open items (a learner or the facilitator must do these; the tools cannot)

- **Three hint usefulness judgements** (table above). PENDING HUMAN ACTION.
- **Second-learner review** of the uncommitted diff, with the review decision recorded. PENDING HUMAN ACTION.
- **Individual demonstrations and peer replay** (see [SUBMISSION-CHECKLIST](../docs/SUBMISSION-CHECKLIST.md)). PENDING HUMAN ACTION.
- **Facilitator approval** of Haunted Mansion as an alternative game, and the facilitator-prepared adapter. PENDING FACILITATOR APPROVAL.
- **Container-level telemetry, R7 rollback, Argo CD, Git remote, classroom Service.** NOT RUN.
- **Optional:** a learner's manual stop and restart of the server with the same session, and a manual look at the telemetry dashboard. Neither has been recorded.
- **Instructor decisions:** wording of test-plan items B6 and B9 (the page differs from the plan), and whether the page keeps its classic preview before the first game (report section 18).

## Earlier passes

### Index: previous pass (2026-12-12, generated-board code)

Logs and result JSON for this pass are in [mansion-only/historical/review-20261212/](mansion-only/historical/review-20261212). Its status file: [final-status.txt](mansion-only/historical/review-20261212/final-status.txt). Superseded by the 2026-12-14 pass above; kept unchanged.

| ID | Requirement | Evidence file | Status | Notes |
|---|---|---|---|---|
| B-build | Solution builds | [mansion-only/historical/review-20261212/build.log](mansion-only/historical/review-20261212/build.log) | PASS | `dotnet build Academy.slnx -c Release`: 0 warnings, 0 errors |
| G1–G9 | Board generator and solver (rules tests) | [mansion-only/historical/review-20261212/rules-tests.log](mansion-only/historical/review-20261212/rules-tests.log) | PASS | 34/34 (U1–U25 and G1–G9). G9 checks 300 boards in a row |
| J-contract | Hint service contract | [mansion-only/historical/review-20261212/hint-tests.log](mansion-only/historical/review-20261212/hint-tests.log) | PASS | 25/25 (`npm test` in `hint-server/`) |
| H1–H24, J7 | Mansion HTTP suite (`Tests.Mansion`) | [mansion-only/historical/review-20261212/http-suite.log](mansion-only/historical/review-20261212/http-suite.log) | PASS | 25/25, with `TRAINING_FAILURES=1`. H1–H16 and J7 use the classic board; H17–H24 use generated boards |
| B1–B17 | Browser suite (`checks/browser/mansion.mjs`) | [mansion-only/historical/review-20261212/browser-suite.log](mansion-only/historical/review-20261212/browser-suite.log) | PASS | 20/20, headless Chromium. B1–B15 and B6/B9 use the classic board; B16–B17 use generated boards |
| R2 | Rehearsal, mode success (HTTP, browser, hint, restart) | [mansion-only/historical/review-20261212/rehearsal-success/rehearsal-mansion.json](mansion-only/historical/review-20261212/rehearsal-success/rehearsal-mansion.json) | PASS | HTTP 25/25, browser 20/20, hint source `model`, restart retained |
| R2 | Rehearsal, mode validation | [mansion-only/historical/review-20261212/rehearsal-validation/rehearsal-mansion.json](mansion-only/historical/review-20261212/rehearsal-validation/rehearsal-mansion.json) | PASS | HTTP 25/25, browser 20/20, hint source `fallback` |
| R2 | Rehearsal, mode timeout | [mansion-only/historical/review-20261212/rehearsal-timeout/rehearsal-mansion.json](mansion-only/historical/review-20261212/rehearsal-timeout/rehearsal-mansion.json) | PASS | HTTP 25/25, browser 20/20, hint source `fallback` |
| Legacy rows | Sessions stored before per-session boards load on the classic board; a new generated game on the same database works | [mansion-only/historical/review-20261212/checks/legacy-row-evidence.json](mansion-only/historical/review-20261212/checks/legacy-row-evidence.json) | PASS | 9/9 |
| Retired rows | Stored `reference` row → 410 `BOARD_RETIRED`, row unchanged; a retired row named as `previousSessionId` does not block a new game | [mansion-only/historical/review-20261212/checks/retired-row-evidence.json](mansion-only/historical/review-20261212/checks/retired-row-evidence.json) | PASS | 11/11 |
| J4, J5 | Hint service down; malformed reply (API and browser) | [mansion-only/historical/review-20261212/checks/mansion-hint-failure.json](mansion-only/historical/review-20261212/checks/mansion-hint-failure.json) | PASS | 39/39 |
| J6 | Hint envelope contract | [mansion-only/historical/review-20261212/checks/j6.log](mansion-only/historical/review-20261212/checks/j6.log) | PASS | 13/13 |
| P4 | Schema, no new migration | [mansion-only/historical/review-20261212/checks/schema-evidence.json](mansion-only/historical/review-20261212/checks/schema-evidence.json) | PASS | 11/11 |
| P3, R6 | Restart keeps the session | [mansion-only/historical/review-20261212/checks/mansion-restart-evidence.json](mansion-only/historical/review-20261212/checks/mansion-restart-evidence.json) | PASS | 16/16 |
| P5 | Failed write keeps last state | H14 in the HTTP log; [mansion-only/historical/review-20261212/checks/telemetry-mansion.json](mansion-only/historical/review-20261212/checks/telemetry-mansion.json) | PASS | Stored state equal after failure |
| R5 | Telemetry: accepted and failed action (from source) | [mansion-only/historical/review-20261212/checks/telemetry-mansion.json](mansion-only/historical/review-20261212/checks/telemetry-mansion.json); [grafana-queries.json](mansion-only/historical/review-20261212/checks/grafana-queries.json) | PASS (from source) | 11/11. Container telemetry NOT RUN |
| Screens G01–G08 | Generated-board screenshots | [mansion-only/historical/screenshots/generated-board/](mansion-only/historical/screenshots/generated-board) (manifest: `screenshot-manifest.json`) | PASS | 8 captured; values checked by script; 6 opened by eye. Log: [historical/review-20261212/shots-generated.log](mansion-only/historical/review-20261212/shots-generated.log) |
| Screens 01–13 | Classic-board screenshots (compatibility) | [mansion-only/historical/screenshots/classic-compat/](mansion-only/historical/screenshots/classic-compat) (manifest: `screenshot-manifest.json`) | PASS | 13 captured; values checked by script; 2 opened by eye. Log: [historical/review-20261212/shots-classic.log](mansion-only/historical/review-20261212/shots-classic.log) |
| R7 | Rollback drill | [mansion-only/r7-rollback/r7-result.json](mansion-only/r7-rollback/r7-result.json) | PASS (2026-12-11, not re-run) | Release-label change only. Uses the known-good image, which does not contain the generated-board code. Not re-run because it exports the retained volume, which this pass did not touch |
| Human | Team, contributions, second-learner review, three hint judgements, demonstrations, peer replay | [../docs/SUBMISSION-CHECKLIST.md](../docs/SUBMISSION-CHECKLIST.md) | PENDING HUMAN ACTION | Not filled in |
| Facilitator | Approval of Mansion as an alternative game | — | PENDING FACILITATOR APPROVAL | Brief requires a facilitator-prepared adapter |
| Classroom | Argo CD, Git remote, classroom Service | — | NOT RUN | Out of scope for this pass |

### Index: earlier runs (2026-12-11, fixed board, before the feature)

These files are kept as they were. They describe the fixed board and the earlier counts (U1–U25 only, H1–H16, B1–B15).

| ID | Requirement | Evidence file | Status | Notes |
|---|---|---|---|---|
| B-build | Solution builds (earlier) | [mansion-only/build/dotnet-build.log](mansion-only/build/dotnet-build.log) | HISTORICAL | 0 errors, 0 warnings; run 2026-12-11 23:51 |
| U1–U25 | Mansion rules (earlier) | [mansion-only/rules/rules-U1-U25-rerun.log](mansion-only/historical/rules/rules-U1-U25-rerun.log) | HISTORICAL | 25/25, run 2026-12-11 23:51 |
| J-contract | Hint service contract (earlier) | [mansion-only/rules/hint-server-contract-rerun.log](mansion-only/historical/rules/hint-server-contract-rerun.log) | HISTORICAL | 25/25 |
| H1–H16, J7 | Mansion HTTP suite (earlier), mode success | [mansion-only/historical/final-rerun-20261211/rehearsal-success/tests-mansion.log](mansion-only/historical/final-rerun-20261211/rehearsal-success/tests-mansion.log) | HISTORICAL | 17/17 |
| B1–B15 | Browser suite (earlier), mode success | [mansion-only/historical/final-rerun-20261211/rehearsal-success/browser-mansion.log](mansion-only/historical/final-rerun-20261211/rehearsal-success/browser-mansion.log) | HISTORICAL | 18/18 |
| R2 | Rehearsal (earlier), three modes | [mansion-only/historical/final-rerun-20261211/rehearsal-success/rehearsal-mansion.json](mansion-only/historical/final-rerun-20261211/rehearsal-success/rehearsal-mansion.json) (also `-validation`, `-timeout`) | HISTORICAL | Hint source `model`, `fallback`, `fallback`; combined log [rehearse-all.log](mansion-only/historical/final-rerun-20261211/rehearse-all.log) |
| J4, J5 (earlier) | Hint service down; malformed reply | [mansion-only/historical/final-rerun-20261211/checks/J4-J5/mansion-hint-failure.json](mansion-only/historical/final-rerun-20261211/checks/J4-J5/mansion-hint-failure.json) | HISTORICAL | 39/39 |
| J6, P4, R6, R5 (earlier) | Checks on the fixed board | [mansion-only/historical/final-rerun-20261211/checks-J4J5-J6-P4-R6.log](mansion-only/historical/final-rerun-20261211/checks-J4J5-J6-P4-R6.log); [checks/P4/schema-evidence.json](mansion-only/historical/final-rerun-20261211/checks/P4/schema-evidence.json); [checks/R6/mansion-restart-evidence.json](mansion-only/historical/final-rerun-20261211/checks/R6/mansion-restart-evidence.json) | HISTORICAL | J6 13/13, P4 11/11, R6 16/16, R5 11/11 |
| Retired rows (earlier) | Stored `reference` row → 410 | [mansion-only/checks/retired-row/retired-row-evidence.json](mansion-only/checks/retired-row/retired-row-evidence.json) | HISTORICAL | 10/10; re-run: [mansion-only/checks/retired-row-rerun-phase3/](mansion-only/checks/retired-row-rerun-phase3/) |
| API (earlier) | Create, retrieve, valid and invalid move, malformed body, hint, locked door, unknown session, retired board | [mansion-only/api/api-transcript.txt](mansion-only/api/api-transcript.txt) | HISTORICAL | Real responses on the fixed board; script [api-transcript.sh](mansion-only/api/api-transcript.sh) |
| Screens 01–13 (earlier) | Classic-board screenshots, 2026-12-11 | [mansion-only/screenshots/](mansion-only/screenshots/) (top level, manifest `screenshot-manifest.json`) | HISTORICAL | Superseded by `historical/screenshots/classic-compat/` |
| Schema detail | `Sessions(SessionId, BoardId, StateJson)` | [mansion-only/database/schema.txt](mansion-only/database/schema.txt) | PASS | From a copy of a new database; no contents recorded. The stored value format changed in the generated-board work; the table did not |
| R4 | Release pipeline, select, sync, check, stop (local Podman) | [mansion-only/release-workflow/pipeline-result.json](mansion-only/release-workflow/pipeline-result.json) | HISTORICAL | Earlier run on code identical to `e83e712`; not re-run |
| Screen 14 | Database session | — | NOT CAPTURED | Database contents are not shown in a browser; schema in [database/schema.txt](mansion-only/database/schema.txt) |
| Screen 15 | Hint service status | — | NOT CAPTURED | No status page; see J4–J6 |
| Screen 16 | Container running | — | NOT CAPTURED | Terminal output; see [release-workflow/](mansion-only/release-workflow/) |
| Screen 17 | Release pipeline | — | NOT CAPTURED | JSON and logs in [release-workflow/](mansion-only/release-workflow/) |
| Screen 18 | Rollback verification | — | NOT CAPTURED | JSON and logs in [r7-rollback/](mansion-only/r7-rollback/) |
| Screen 19 | Telemetry dashboard | — | NOT CAPTURED | Grafana from an earlier pass requires a login; not used |
| Screen 20 | Test results | — | NOT CAPTURED | Text logs above |
| P1 | Legacy reference row | (legacy 3×3 record, removed 2026-12-14) | HISTORICAL | Replaced by retired-row check |
| R1 | Reference rehearsal | (legacy 3×3 record, removed 2026-12-14) | HISTORICAL | Legacy 3×3 |
| R3 | Reference known-good provenance | (legacy 3×3 record, removed 2026-12-14) | HISTORICAL | Legacy 3×3; no Mansion known-good image exists |

## Folder structure

```
evidence/
├── EVIDENCE-INDEX.md                 this file
├── mansion-only/                     ACTIVE evidence
│   ├── README.md                     folder guide
│   ├── SCREENSHOT-INDEX.md           screenshots: what, how, values, and NOT CAPTURED reasons
│   ├── final-verification-20261214/  CURRENT: 2026-12-14 build, tests, verifiers, rehearsals, checks (status.txt, logs, result-files/)
│   ├── historical/review-20261212/              previous pass on the generated-board code (logs and result JSON)
│   ├── screenshots/
│   │   ├── current-20261214/         CURRENT: 24 PNG in gameplay/, scoring/, generated-board/, hint-service/, game-completion/, api/, persistence/, not-captured/ + manifest and run log
│   │   ├── generated-board/          2026-12-12: G01–G08 PNG + screenshot-manifest.json
│   │   ├── classic-compat/           2026-12-12: 01–13 PNG + screenshot-manifest.json (fixed board)
│   │   (moved to historical/)         earlier 01–13 PNG + manifest (2026-12-11, HISTORICAL): historical/screenshots/top-level-2026-12-11/
│   ├── build/                        dotnet build log (earlier)
│   ├── historical/rules/                        U1–U25 and hint-server contract (earlier)
│   ├── historical/rules-and-hint/               earlier rules and hint logs (HISTORICAL)
│   ├── historical/final-rerun-20261211/         earlier rehearsal (3 modes), J4/J5, J6, P4, R6, R5 (fixed board)
│   ├── api/                          api-transcript.txt and the script that made it (fixed board)
│   ├── database/                     schema.txt
│   ├── checks/                       earlier check outputs (J4-J5, J6, P4, R5, R6, retired-row)
│   ├── release-workflow/             local Podman pipeline records (HISTORICAL)
│   └── r7-rollback/                  R7 drill (2026-12-11, not re-run)
├── pre-migration-mansion/            HISTORICAL Mansion runs before the 3×3 removal
└── (legacy 3×3 record, removed 2026-12-14)        LEGACY 3×3 — not Mansion evidence
```

## Reproducing the checks

From `projects/p5/source/` (quote paths that contain spaces). Use a new scratch folder for each workspace.

```
dotnet build Academy.slnx -c Release
dotnet test Rules.Mansion.Tests/Rules.Mansion.Tests.csproj -c Release
(cd hint-server && npm test)
python3 checks/mansion_rehearse.py --hint-mode success|validation|timeout --workspace <new dir>
python3 checks/mansion_legacy_row_check.py --source <this dir> --workspace <new dir>
python3 checks/mansion_retired_row_check.py --source <this dir> --workspace <new dir>
python3 checks/mansion_hint_failure_check.py --source <this dir> --workspace <new dir>
(cd checks && python3 mansion_hint_contract_check.py --source <this dir> --workspace <new dir>)
python3 checks/mansion_schema_check.py --source <this dir> --workspace <new dir> --base main
python3 checks/mansion_restart_check.py --source <this dir> --workspace <new dir> --port <free port>
python3 checks/mansion_telemetry.py --workspace <new dir>
node checks/browser/mansion.mjs <baseUrl> success        # needs a running API and hint service
node checks/browser/mansion-evidence-capture.mjs <baseUrl> evidence/mansion-only/screenshots/current-20261214
```

The HTTP suite runs as `BASE_URL=<baseUrl> TRAINING_FAILURES=1 dotnet run --project Tests.Mansion -c Release`, with the API started with `TRAINING_FAILURES=1` as well.

The full 2026-12-14 run is in [mansion-only/final-verification-20261214/status.txt](mansion-only/final-verification-20261214/status.txt), and its script is [run-final-verification.sh](mansion-only/final-verification-20261214/run-final-verification.sh) in the same folder.

Commands run in the 2026-12-12 pass and their outputs are in [mansion-only/historical/review-20261212/](mansion-only/historical/review-20261212).
