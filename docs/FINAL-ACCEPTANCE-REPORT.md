# Final acceptance report: Haunted Mansion Mystery (5×5)

Written for: the instructor and reviewers.

This report supersedes the earlier [ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md). Where the two differ, this one is current. Results from before the generated-board feature are marked HISTORICAL.

## Status words

| Status | Meaning |
|---|---|
| PASS | Run on the current code, and the log or record is linked. |
| FAIL | Run and failed. None of the required items failed in the 2026-12-12 pass. |
| NOT RUN | Not executed in this submission. |
| NOT CAPTURED | Requested, but could not be captured through the real application or tooling. Reason given. |
| PENDING HUMAN ACTION | Needs a named person to act. Not filled in on anyone's behalf. |
| PENDING FACILITATOR APPROVAL | Needs the instructor. |
| HISTORICAL | Evidence from an earlier run (its provenance is stated). It was not re-run in the 2026-12-12 pass. |

## Code under test

- Branch `haunted-mansion`. HEAD is `9ff5455`. The generated-board feature and this review are **uncommitted** (21 modified tracked files and 16 new files or folders; the list is in the appendix). Nothing is committed, pushed or merged.
- `main` remains at `eb484cc`.
- The 2026-12-12 pass ran on the working tree, which includes the uncommitted changes. The rehearsal copies of the code were made from that working tree; their `sourceCommit` field records HEAD `9ff5455`, not the uncommitted changes.

## Summary of the 2026-12-14 pass (current)

- **Code:** unchanged from the 2026-12-12 pass. No repository code was changed in this pass, except a new capture script (`checks/browser/mansion-evidence-capture.mjs`) and this evidence package. Nothing committed, pushed, merged or rebased.
- **Build:** four Release projects, each exit 0, 0 warnings, 0 errors. Built into separate output folders so the running game's binary was not replaced.
- **Tests (all exit 0):** rules and generator 34/34; hint service 25/25; HTTP H1–H24 and J7 25/25; independent API verifier 184/184 checks over 25 chained random boards (cheapest route 14–22); real-click browser verifier 43/43; browser suite 20/20; rehearsal in three hint modes (`passed: true`; hint sources `model`, `fallback`, `fallback`); legacy rows 9/9; retired rows 11/11; hint failures J4/J5 39/39; hint contract J6 13/13; schema P4 11/11; restart R6 16/16; telemetry R5 from source (exit 0).
- **Screenshots:** 24 genuine page screenshots in `evidence/mansion-only/screenshots/current-20261214/`, from a separate instance on a scratch database. The capture script made 50 expectation checks, all PASS. See section 15.
- **Hint service:** the running game's API has no `HINT_URL`, so it used the default port 5056, where nothing was listening. The hint service was started there (success mode, simulated). Hints were tested through the API and the page: legal, and state unchanged. Section 20.
- **Not run:** R7 rollback (it exports the retained data volume), container-level telemetry, Argo CD, Git remote and classroom Service. The facilitator approval and human items are still pending.

## Summary of the 2026-12-12 pass (superseded by the 2026-12-14 pass above; kept for the record)

- **Each New game is a random 5×5 arrangement.** Walls, three clues, the key, two ghosts, the locked door and the exit are placed at random. The start stays at (0,4). The rules engine solves each board; only boards whose cheapest winning route costs 14–22 moves (ghost penalties included) are kept, so every board can be won inside the 26-move budget.
- **A new game never repeats the layout of the game it replaces.** The page sends the current session ID; the server draws again until the layout differs.
- **Sessions keep their own board.** Loading or refreshing restores the same arrangement. Sessions stored before this change still load, on the classic board.
- **Results:** build 0 warnings, 0 errors. Rules 34/34. Hint service 25/25. HTTP H1–H24 and J7 25/25. Browser 20/20. Rehearsal passed in all three hint modes. Legacy rows 9/9. Retired rows 11/11. Hint failures J4/J5 39/39. Hint contract J6 13/13. Schema P4 11/11. Restart R6 16/16. Telemetry R5 11/11 (from source). All exit 0, logs in [evidence/mansion-only/historical/review-20261212/](../evidence/mansion-only/historical/review-20261212).
- **Not done:** the R7 rollback drill was not re-run (section 13). Classroom integration was not run (section 12). Human and facilitator items are still pending (section 19).

## 1. Project overview

Haunted Mansion Mystery is a single-player puzzle game on a 5×5 board. The detective starts at (0,4), collects three clues and a key, opens the locked door and reaches the exit, using at most 26 moves. Two ghosts cost 2 moves and 5 points on first contact. Winning adds one point per move left.

Each New game is a new arrangement of the walls and objects. The fixed layout from the approved design is still available as the **classic board** (section 2.2). The earlier 3×3 Treasure Hunt was removed from this project; its evidence is kept separately and is not evidence for this game (legacy 3×3 record, removed 2026-12-14)).

## 2. Game design

### 2.1 Rules (unchanged by the feature)

Source of truth: `Rules/MansionRules.cs` (C#), which the generator and solver also use. Rules: a rejected move costs no moves. Evaluation order: game complete, invalid request, illegal move (edge or wall), door locked, exit locked. Each step costs one move. A first ghost encounter adds 2 moves and costs 5 score. The win bonus is one point per move left. Moves never go below zero.

### 2.2 Two kinds of board

**Generated board (the default).** `Rules/MansionBoardGenerator.cs`:

- Start always (0,4). Placed at random: 5 to 8 walls; three clues (+10 each); the key (+5); one locked door; ghosts A and B (2 moves and 5 score each on first entry); the exit. Objects and walls never share a cell, and none sits on the start.
- Each candidate is solved by Dijkstra search over `MansionRules.Evaluate`. A candidate is kept only if it has a winning route whose cost (moves used plus ghost penalties) is between 14 and 22. The lower bound excludes trivial boards; the upper bound keeps at least 4 moves to spare. These two numbers are design choices made for this feature. They are not from the brief and have not been playtested.
- Because the solver uses the game's own rules, every required object is reachable on the winning route, and ghost penalties count toward solvability.
- The generator rejects a candidate that has the same layout as the previous game (`Layout` signature).

**Classic board (`layout: "classic"`).** The approved fixed board, kept for compatibility and the scripted tests:

| Element | Position | Effect |
|---|---|---|
| Start | (0,4) | 26 moves |
| Clues 1, 2, 3 | (1,0), (0,2), (3,3) | +10 each |
| Key | (2,4) | +5 |
| Locked door | (3,0) | opens with the key |
| Ghost A, Ghost B | (2,3), (4,2) | -2 moves, -5 score, once per ghost |
| Exit | (4,0) | win only with all clues and the key |
| Walls | (1,1), (2,0), (2,1), (2,2), (0,3), (3,4), (4,1) | block movement |

The official route on the classic board is 20 steps. It ends with score 34 and 4 moves left.

## 3. Architecture

| Part | Location | Notes |
|---|---|---|
| Rules | `Rules/` (`Academy.Rules.Mansion`) | Rules, board types, board generator, board document (JSON shape). |
| API | `Api/` | ASP.NET Core 10 minimal API. Serves `mansion-5x5`. |
| Storage | `Api/` + SQLite | `Sessions(SessionId, BoardId, StateJson)`. `StateJson` is `{ "board": …, "state": … }` for sessions created from this change on. Earlier rows hold the bare state. |
| Page | `Api/wwwroot/mansion.html`, `mansion.js`, `mansion-client.js`, `mansion.css` | Static page served at `/`. Draws the board from each session's response. |
| Hint service | `hint-server/` (Node) | Unchanged. Chooses only among directions the API sends. Holds no board, wall or movement rules. |
| Checks | `checks/` (Python), `checks/browser/` (Playwright) | Rehearsal, restart, schema, hint failures, hint contract, telemetry, retired rows, legacy rows, screenshots. |
| Release | `release/p5_release.py` | P5-owned wrapper around the supplied `release.py` (read-only). |

## 4. Backend implementation

- Routes (`Api/Routes.cs`): `GET /api/boards/{id}`, `POST /api/sessions`, `GET /api/sessions/{id}`, `POST /api/sessions/{id}/actions`, `POST /api/sessions/{id}/hint`, `GET /health`.
- `POST /api/sessions` accepts an optional `layout` (`generated` by default, or `classic`) and an optional `previousSessionId`. A bad `layout` or a non-text `previousSessionId` gives 400 `INVALID_REQUEST`. An unknown `previousSessionId`, a session of another board, or a retired row is ignored and the game is still created.
- Every session response (create, get, action, hint) carries the session's own `board`.
- `GET /api/boards/mansion-5x5` returns the classic board. It is kept for compatibility.
- There is no separate restart endpoint. "Restart" in the page is **New game**, which creates a new session.
- Errors use the envelope `{code, message, requestId}`. Codes: `ILLEGAL_ACTION` (409), `DOOR_LOCKED` (409), `EXIT_LOCKED` (409), `GAME_COMPLETE` (409), `NOT_FOUND` (404), `INVALID_REQUEST` (400), `SAVE_FAILED` (500), `HINT_UNAVAILABLE` (503), `BOARD_RETIRED` (410).

## 5. Frontend implementation

- One page, `mansion.html`, served at `/`. Movement by four buttons; hint by **Get a hint**; the session ID is saved in `localStorage` and restored on refresh; the Load box resumes a session by ID.
- **New game** sends the current session ID as `previousSessionId`, so the new arrangement differs from the one being left.
- Before the first game the page shows the classic board as a preview. The first New game or Load replaces it with that session's own board. (Limitation: see section 18.)
- Sprites are inline SVG. Each tile has a text label for screen readers.

## 6. Rules engine and generator tests

`Rules.Mansion.Tests`: 34 tests, all passing.

- U1–U25: the rules (unchanged).
- G1: every generated board is structurally valid (no overlaps, nothing on walls or the start, counts and values correct).
- G2: every generated board is solvable within the budget and inside the 14–22 band.
- G3: the solver's route wins when played through the rules, and the score matches the formula.
- G4: several new games give different arrangements.
- G5: the same seed gives the same board.
- G6: overlap, wall and out-of-bounds errors are detected.
- G7: the classic board solves within the official route's cost.
- G8: a new game never repeats the previous layout (200 games in a row).
- G9: 300 games in a row are all valid, solvable in the band, and differ from each other.

## 7. Hint service

- Design (decision C): the C# server computes the permitted directions, the position and an advice target, and sends them. The hint service chooses among the permitted directions only. Its code (`hint-server/server.mjs`) contains no board, wall, door or ghost rules.
- Modes: `success` (source `model`), `validation` and `timeout` (source `fallback`). The `success` mode is a deterministic simulation, not a live AI model. A reply that breaks the contract becomes HTTP 503 `HINT_UNAVAILABLE`, and game state is never changed by a hint.
- Hints on generated boards: the server computes legal directions on each game's own board (H21, and screenshot G07).

## 8. API

Documented in [API-CONTRACT-MANSION.md](API-CONTRACT-MANSION.md). Summary of the behaviour checked by the HTTP suite:

| Step | Request | Response |
|---|---|---|
| Create (generated) | `POST /api/sessions` `{"boardId":"mansion-5x5"}` | 201, a new arrangement |
| Create (classic) | `POST /api/sessions` `{"boardId":"mansion-5x5","layout":"classic"}` | 201, the fixed board |
| Create (new layout) | `POST /api/sessions` with `previousSessionId` | 201, a layout different from that session's |
| Bad layout | `layout` = "hard" or `7` | 400 `INVALID_REQUEST` |
| Retrieve | `GET /api/sessions/{id}` | 200, the same board and state as at creation |
| Valid move | `POST …/actions` | 200 |
| Invalid move | into the edge or a wall | 409 `ILLEGAL_ACTION` |
| Locked door | into the door without the key | 409 `DOOR_LOCKED` |
| Malformed body | unknown action type | 400 |
| Hint | `POST …/hint` | 200, state unchanged |
| Unknown session | `GET /api/sessions/no-such-session` | 404 `NOT_FOUND` |
| Retired board | `GET /api/boards/reference`, `POST /api/sessions` `reference` | 404 |
| Retired stored row | GET, action, hint on a stored `reference` row | 410 `BOARD_RETIRED` |

The real-response transcript in [mansion-only/api/api-transcript.txt](../evidence/mansion-only/api/api-transcript.txt) is HISTORICAL. It was made on the fixed board before the feature.

## 9. Database and persistence

- Schema: one table `Sessions(SessionId TEXT PK, BoardId TEXT, StateJson TEXT)` plus EF Core's history tables. Migration `20261010222958_InitialSessions` only. No new migration (P4, 11/11).
- The value stored in `StateJson` changed for new sessions: it now holds the board and the state. Rows written before the change hold the bare state and are read as the classic board. The legacy-row check (9/9) covers both kinds in one database: it loads an old row, plays a move on it, and creates a new generated game on the same database.
- Persistence of generated games, checked in the browser and over HTTP:
  - Refresh restores the same session and arrangement (B17; screenshot G04).
  - Loading an earlier game restores its original arrangement (screenshot G06; H19 and H20).
  - A new New game makes a new arrangement and leaves earlier games unchanged (H20; B16; screenshots G02, G05).
  - A restart of the API keeps the session (R6, 16/16).
- Retired rows are refused with 410 and never modified (section 8).
- No retained database was opened or changed in this pass.

## 10. Testing

### 10.0 Final pass, 2026-12-14 (current)

Status file and logs: [evidence/mansion-only/final-verification-20261214/](../evidence/mansion-only/final-verification-20261214/) (`status.txt` has a timestamp and exit code for each step). Test inputs and scratch databases: `projects/p5/work/e2e-20261214/` (outside the repository).

| Area | Command | Result | Evidence |
|---|---|---|---|
| Build (4 projects) | `dotnet build <project> -c Release -o <scratch>` | exit 0; 0 warnings; 0 errors | [build-*.log](../evidence/mansion-only/final-verification-20261214/) |
| Rules U1–U25 and generator G1–G9 | `dotnet test Rules.Mansion.Tests -c Release` | PASS 34/34 | [rules-tests.log](../evidence/mansion-only/final-verification-20261214/rules-tests.log) |
| Hint service contract | `npm test` in `hint-server/` | PASS 25/25 | [hint-service-tests.log](../evidence/mansion-only/final-verification-20261214/hint-service-tests.log) |
| HTTP H1–H24, J7 | `Tests.Mansion`, scratch API on 5960 | PASS 25/25 | [http-suite.log](../evidence/mansion-only/final-verification-20261214/http-suite.log) |
| Independent API and rules verifier (25 boards) | `verify_api.py` (model written from the documented rules) | PASS 184/184 checks; 1286 raw assertions, 0 failures; cheapest route 14–22 | [api-verifier.log](../evidence/mansion-only/final-verification-20261214/api-verifier.log) |
| Real-click browser verifier | `verify_browser.mjs` | PASS 43/43; 0 page errors; 2 expected 409 responses | [browser-verifier.log](../evidence/mansion-only/final-verification-20261214/browser-verifier.log) |
| Browser B1–B17 (20 checks) | `checks/browser/mansion.mjs`, mode success | PASS 20/20 | [browser-suite.log](../evidence/mansion-only/final-verification-20261214/browser-suite.log) |
| Rehearsal, success / validation / timeout | `checks/mansion_rehearse.py` | `passed: true` each; hint sources `model`, `fallback`, `fallback` | [result-files/](../evidence/mansion-only/final-verification-20261214/result-files/) |
| Legacy rows | `checks/mansion_legacy_row_check.py` | PASS 9/9 | [legacy-row.log](../evidence/mansion-only/final-verification-20261214/legacy-row.log) |
| Retired rows | `checks/mansion_retired_row_check.py` | PASS 11/11 | [retired-row.log](../evidence/mansion-only/final-verification-20261214/retired-row.log) |
| Hint failures J4/J5 (API and browser) | `checks/mansion_hint_failure_check.py` | PASS 39/39 | [hint-failure.log](../evidence/mansion-only/final-verification-20261214/hint-failure.log) |
| Hint contract J6 | `checks/mansion_hint_contract_check.py` | PASS 13/13 | [hint-contract.log](../evidence/mansion-only/final-verification-20261214/hint-contract.log) |
| Schema P4 | `checks/mansion_schema_check.py` | PASS 11/11 | [schema.log](../evidence/mansion-only/final-verification-20261214/schema.log) |
| Restart R6 | `checks/mansion_restart_check.py --port 5072` | PASS 16/16 | [restart.log](../evidence/mansion-only/final-verification-20261214/restart.log) |
| Telemetry R5 (from source) | `checks/mansion_telemetry.py` | exit 0, PASS (from source) | [telemetry-r5.log](../evidence/mansion-only/final-verification-20261214/telemetry-r5.log) |
| Screenshots, current package | `checks/browser/mansion-evidence-capture.mjs` | 24 PNG; 50 expectations PASS; 0 unexpected console messages | [screenshots/current-20261214/](../evidence/mansion-only/screenshots/current-20261214/) |
| R7 rollback | — | NOT RUN | — |
| Container-level telemetry | — | NOT RUN | — |
| Argo CD, Git remote, classroom Service | — | NOT RUN | — |

Hint-service checks in this pass used the success-mode hint service on port 5056 (simulated, not a real model) and the classic and generated boards through the API and the page. Browser checks used headless Chromium only.

### 10.1 Final pass, 2026-12-12 (generated-board code, superseded)

Logs in [evidence/mansion-only/historical/review-20261212/](../evidence/mansion-only/historical/review-20261212).

| Area | Command | Result | Evidence |
|---|---|---|---|
| Build | `dotnet build Academy.slnx -c Release` | 0 warnings, 0 errors. Exit 0 | [build.log](../evidence/mansion-only/historical/review-20261212/build.log) |
| Rules U1–U25 and generator G1–G9 | `dotnet test Rules.Mansion.Tests -c Release` | PASS 34/34 | [rules-tests.log](../evidence/mansion-only/historical/review-20261212/rules-tests.log) |
| Hint service contract | `npm test` in `hint-server/` | PASS 25/25 | [hint-tests.log](../evidence/mansion-only/historical/review-20261212/hint-tests.log) |
| HTTP H1–H24, J7 | `Tests.Mansion` against the scratch API (training failures on) | PASS 25/25 | [http-suite.log](../evidence/mansion-only/historical/review-20261212/http-suite.log) |
| Browser B1–B17 (20 checks) | `checks/browser/mansion.mjs`, mode success | PASS 20/20 | [browser-suite.log](../evidence/mansion-only/historical/review-20261212/browser-suite.log) |
| Rehearsal, mode success | `checks/mansion_rehearse.py` (HTTP, browser, hint, restart) | PASS; hint source `model` | [rehearsal-success/](../evidence/mansion-only/historical/review-20261212/rehearsal-success) |
| Rehearsal, mode validation | same | PASS; hint source `fallback` | [rehearsal-validation/](../evidence/mansion-only/historical/review-20261212/rehearsal-validation) |
| Rehearsal, mode timeout | same | PASS; hint source `fallback` | [rehearsal-timeout/](../evidence/mansion-only/historical/review-20261212/rehearsal-timeout) |
| Legacy rows | `checks/mansion_legacy_row_check.py` | PASS 9/9 | [checks/legacy.log](../evidence/mansion-only/historical/review-20261212/checks/legacy.log) |
| Retired rows (incl. retired `previousSessionId`) | `checks/mansion_retired_row_check.py` | PASS 11/11 | [checks/retired-row-evidence.json](../evidence/mansion-only/historical/review-20261212/checks/retired-row-evidence.json) |
| Hint failures J4/J5 (API and browser) | `checks/mansion_hint_failure_check.py` | PASS 39/39 | [checks/mansion-hint-failure.json](../evidence/mansion-only/historical/review-20261212/checks/mansion-hint-failure.json) |
| Hint contract J6 | `checks/mansion_hint_contract_check.py` | PASS 13/13 | [checks/j6.log](../evidence/mansion-only/historical/review-20261212/checks/j6.log) |
| Schema P4 | `checks/mansion_schema_check.py` | PASS 11/11 | [checks/schema-evidence.json](../evidence/mansion-only/historical/review-20261212/checks/schema-evidence.json) |
| Restart R6 / P3 | `checks/mansion_restart_check.py --port 5072` | PASS 16/16 | [checks/mansion-restart-evidence.json](../evidence/mansion-only/historical/review-20261212/checks/mansion-restart-evidence.json) |
| Telemetry R5 (from source) | `checks/mansion_telemetry.py` | PASS 11/11 | [checks/telemetry-mansion.json](../evidence/mansion-only/historical/review-20261212/checks/telemetry-mansion.json) |
| Screenshots, generated board | `checks/browser/mansion-screenshots-generated.mjs` | ALL VALUES AS EXPECTED (8 images) | [historical/screenshots/generated-board/](../evidence/mansion-only/historical/screenshots/generated-board) |
| Screenshots, classic board | `checks/browser/mansion-screenshots.mjs` | ALL VALUES AS EXPECTED (13 images) | [historical/screenshots/classic-compat/](../evidence/mansion-only/historical/screenshots/classic-compat) |

Caveats: headless Chromium only. The rehearsal's browser and HTTP steps run on the classic board where a fixed route is needed. Some wording in the test plan differs from the page (section 18).

### 10.2 Earlier runs (HISTORICAL, 2026-12-11, fixed board, before the feature)

Kept for reference: rules U1–U25 25/25; HTTP H1–H16 and J7 17/17 per mode; browser B1–B15 18/18 per mode; J4/J5 39/39; J6 13/13; P4 11/11; R6 16/16; R5 11/11; retired rows 10/10. Their logs are in [evidence/mansion-only/](../evidence/mansion-only/) (see its README for each folder's status).

## 11. Containerisation

- The API image and the hint-service image are built by the release pipeline. The API image for the earlier release run: `localhost/academy-w5-api:mansion-candidate-e83e71212043`, image ID `004f2f337dda4440d90bdd14d3ad892c41169aca3c0b4595f2145179cd7bfa9d`, built from source commit `e83e712`. **HISTORICAL.** It does not contain the generated-board code.
- Container build and running image are text logs, not screenshots (screenshots 16 and 17 NOT CAPTURED).
- No container image was built in the 2026-12-12 pass.

## 12. Release process

Local Podman only. Stages on the earlier run (HISTORICAL, all exit 0): `init`, `pipeline`, `select`, `sync`, `check`, `stop` (retained storage kept). Evidence: [release-workflow/](../evidence/mansion-only/release-workflow/).

Not run: Argo CD, the classroom Git remote (`W5_GITOPS_REMOTE`), and the classroom Service. **NOT RUN.**

## 13. Rollback

R7 drill, executed 2026-12-11 in an isolated workspace with its own Podman pod and data volume. Four stages: v1 → v2 → v1 → v2, with the session envelope equal to stage 1 at every stage. **PASS** (`r7-result.json`: `passed: true`). HISTORICAL for the current code.

| Stage | Image ID | Release header | Session envelope equal |
|---|---|---|---|
| v1 | `a3652b7a4af5b74bd188d062983baf973828fac9cef78ac09ff141f672d044c0` (`mansion-candidate-802b199d42c8`) | `mansion-candidate` | created here |
| v2 | `6510e43edf6ad9b9f722002984d60a9bb05bc40cc66377480bb7b57883e375fd` (`mansion-candidate-r7-v2-c185e340bfa3`) | `mansion-candidate-r7-v2` | yes |
| v1 rollback | as v1 | `mansion-candidate` | yes |
| v2 restore | as v2 | `mansion-candidate-r7-v2` | yes |

Evidence: [r7-rollback/](../evidence/mansion-only/r7-rollback/).

**Not re-run on 2026-12-12.** The drill exports the retained Mansion data volume, and this pass was not allowed to touch the retained database. Its known-good image does not contain the generated-board code, so this pass's changes do not affect it.

**Limit:** v2 differs from v1 only in the release label. This shows release-image rollback and session continuity. It does **not** show compatibility across a rules or database-schema change.

## 14. Telemetry

R5 (2026-12-12, from source): accepted action HTTP 200, failed action (injected save failure) HTTP 500 `SAVE_FAILED`, stored state after the failure equal to the last confirmed state. 11/11. Records are in [historical/review-20261212/checks/](../evidence/mansion-only/historical/review-20261212/checks).

- **Limit:** not run inside the release container. Container-level telemetry: **NOT RUN.**
- The check creates its own collector stack and removes it afterwards; this pass left no pod of its own. Two telemetry pods that are not part of this pass (`academy-w5-tel-f11a0e9c`, running; `academy-w5-tel-6aeb527a`, exited) were not touched.
- Dashboard screenshot (19): **NOT CAPTURED**. The Grafana instance from an earlier pass requires a login. No credentials were used.

## 15. Screenshots

**Current package, 2026-12-14** (`evidence/mansion-only/screenshots/current-20261214/`, 24 images). Captured by `checks/browser/mansion-evidence-capture.mjs` with real clicks in headless Chromium. Folders: `generated-board/`, `gameplay/`, `scoring/`, `hint-service/`, `game-completion/`, `api/`, `persistence/`, `not-captured/`. Each entry in [screenshot-manifest.json](../evidence/mansion-only/screenshots/current-20261214/screenshot-manifest.json) records the file, what it shows, how it was captured, the session ID, expected and actual values, and the result. The run log is [capture-run.log](../evidence/mansion-only/screenshots/current-20261214/capture-run.log): 50 expectation checks, all PASS.

- **Board generation:** the initial screen (classic preview, values `-`, controls disabled); three New game boards with different arrangements; a move on board 3.
- **Gameplay and scoring:** the official classic route, one step at a time: movement, key (+5), clue (+10), ghost A penalty (-5 score, -2 moves), clue 3, exit. The values match the rules at each step.
- **Rejections:** locked door without the key (`DOOR_LOCKED`); walls and edges (`ILLEGAL_ACTION`). Each leaves moves and score unchanged.
- **Hint:** the simulated hint, and the unchanged state after it.
- **Completion:** win (score 34, 4 moves left) with controls disabled; game over (26 moves used, lost); New game after game over.
- **API:** the real session response for a generated board, and the real `NOT_FOUND` response.
- **Persistence:** reload restores board 3; loading board 1 after two later games restores its original arrangement; reloading a won game shows the win.
- **Not captured:** generated-board win, locked door and loss (the script drives the classic route; the generated-board win is tested over HTTP by H18); the 400 response for an unknown layout (a browser page cannot send that POST); the hint service on its own.
- **Opened by eye:** `01-initial-game-screen`, `09-ghost-encounter-penalty`, `11-game-won`, `14-locked-door-rejected`.
- **Note on the first run:** the first run's first-screen expectation was wrong (it expected `(0,4)` before any game). The screenshot showed the page correct, so the expectation was corrected and the package was captured again. The earlier run's files were replaced; the page was not changed.

Earlier sets, kept unchanged: `historical/screenshots/generated-board/` and `historical/screenshots/classic-compat/` (2026-12-12), and the top level (2026-12-11, HISTORICAL). Full list: [SCREENSHOT-INDEX.md](../evidence/mansion-only/SCREENSHOT-INDEX.md).

- **Generated board** (`historical/screenshots/generated-board/`, 8 images, G01–G08): the arrangement changes between New games; the page's values are checked against the stored board and state; three New game boards differ; a refresh and a load restore the same arrangement; a hint changes nothing; a refused move is shown as HTTP 409 with nothing changed. The moves are chosen by the first direction the server accepts, not by a solver route.
- **Classic board** (`historical/screenshots/classic-compat/`, 13 images): the fixed route and its values, including the win (score 34, 4 moves left) and the loss.
- The 13 images in `evidence/mansion-only/historical/screenshots/top-level-2026-12-11/` are the earlier capture (2026-12-11), kept unchanged and marked HISTORICAL.

Checked by eye: generated G01, G03, G05, G06, G07, G08; classic 09, 11. The other images were checked by script only.

Screens 14–20 are NOT CAPTURED, with reasons in the index. Generated-board win, locked-door and loss screens are not captured: the win path is tested by H18 instead.

## 16. Acceptance criteria

| ID | Criterion | Status | Evidence |
|---|---|---|---|
| G1–G9 | Board generator: validity, solvability, band, variety, repeat rule | PASS 9/9 | section 10.1 |
| U1–U25 | Mansion rules | PASS 25/25 | section 10.1 |
| H1–H24, J7 | HTTP API behaviour (H17–H24 generated boards) | PASS 25/25 | section 10.1 |
| B1–B17 | Browser behaviour (B16–B17 generated boards) | PASS 20/20 | section 10.1 |
| J1–J3, J7 | Hint success, timeout, validation | PASS | rehearsals (hint source `model`, `fallback`, `fallback`) |
| J4, J5 | Hint service down; malformed reply | PASS 39/39 | section 10.1 |
| J6 | Hint envelope contract | PASS 13/13 | section 10.1 |
| L1 | Sessions stored before per-session boards still load; new games work on the same database | PASS 9/9 | section 10.1 |
| P1 | Legacy reference row | HISTORICAL (replaced by the retired-row check) | (legacy 3×3 record, removed 2026-12-14) |
| P2 | Reference game unchanged | HISTORICAL (reference removed) | n/a |
| P3, R6 | Restart keeps the session | PASS 16/16 | section 10.1 |
| P4 | Schema unchanged | PASS 11/11 | section 10.1 |
| P5 | Failed write keeps last state | PASS | H14 in the HTTP suite; R5 |
| R1 | Reference rehearsal | HISTORICAL (reference removed) | (legacy 3×3 record, removed 2026-12-14) |
| R2 | Mansion rehearsal, three modes | PASS (2026-12-12) | section 10.1 |
| R3 | Known-good provenance | HISTORICAL (reference image; no Mansion known-good image exists in this release) | (legacy 3×3 record, removed 2026-12-14) |
| R4 | Release check, local | HISTORICAL (earlier run, identical code before the feature) | section 12 |
| R5 | Telemetry: accepted and failed action | PASS from source (2026-12-12); container NOT RUN | section 14 |
| R7 | Rollback and session continuity | PASS (2026-12-11, not re-run) with release-label limit | section 13 |
| Classroom Argo CD, Git remote, Service | integration | NOT RUN | — |

## 17. Review of the generated-board feature (2026-12-12)

The working tree was reviewed file by file: the generator, the document model, the API session creation and loading, the contract and routes, the page, and all modified tests and checks.

**Problems found and fixed**

1. **Repeat rule missing.** The brief asks that a new game never equal the previous board. The generator did not check it. *Fix:* `MansionBoardGenerator.Generate(random, previous)` rejects the previous layout; `POST /api/sessions` accepts an optional `previousSessionId`; the page sends the current session ID on New game. Tests: G8, G9, H24, and screenshots G02 and G05.
2. **A retired row could block a new game.** Naming a retired `reference` row as `previousSessionId` would have raised `RetiredBoardException`, which the API turns into 410 for the whole request. *Fix:* the lookup ignores a retired row. The retired-row check now also creates a game with a retired `previousSessionId` and expects 201 (11/11).
3. **Screenshots showed the fixed board only.** *Fix:* a generated-board capture script and 8 new images; the classic capture was repeated with the current code and kept in its own folder.
4. **Documents described the board as fixed.** The contract's summary table said "fixed board for every game" and had no `previousSessionId`; the final report's board, testing and screenshot sections were out of date; the README did not mention the repeat rule; the planning document gave the winning route without saying it was the classic board. *Fix:* all updated (section 19 lists them).
5. **Scripts used fixed moves.** Several checks and the browser helper still created games on the fixed board. *Fix (earlier in this feature):* those calls ask for `layout: "classic"` explicitly.
6. **Screenshot checker false positive.** When the detective stands on a ghost, that tile's label starts with "Detective, you are here". The checker required the label to start with "Ghost". *Fix:* the checker matches the label anywhere in the tile text. The game was right; the checker was wrong.
7. **Screenshots written outside the repository.** A path error put the first captures in the project folder above the repository. *Fix:* moved into `source/evidence/mansion-only/screenshots/`. The folder that was created by mistake was removed.
8. **Scratch processes not stopped.** The final run's stop step recorded a wrapper shell's PID, so the API and hint service it had started kept running. *Fix:* both were found by port and stopped by PID after they had been checked to be the run's own processes. Nothing else was stopped.
9. **Stray file.** A malformed shell command created an empty `/tmp/unused` file. *Fix:* removed.
10. **API started from the wrong folder serves no page.** The API's content root must be the `Api` folder, or `wwwroot` is not found and `/` returns 404. *Fix:* the scratch API was restarted from `Api/`. Noted in section 20 for manual testing.

**Reviewed and found correct**

- Overlaps, walls and bounds: checked by `Problems` and by G1, G9.
- Solvability within 26 moves with ghost penalties: the solver uses the rules engine; G2, G3 and G9 check the route through the rules; H18 plays a generated route through the API.
- Start stays (0,4): G1; H17.
- Locked door and exit: the solver's route opens the door with the key and reaches the exit only with all clues and the key (G3).
- Hint service on generated boards: H21 (legal direction on the session's own board), screenshot G07.
- Routes and contract: create, get, action and hint return the session's board; bad `layout` and `previousSessionId` values give 400; `reference` is refused.
- Storage: the new format round-trips; the legacy format still loads.

**Observations, not changed**

- The stored board is trusted when a session is loaded. The generator's structural checks are not run again on load. Only the server writes this data, so the risk is low; a future change could add the check.
- `Generate` throws after 5000 failed candidates. None failed in the 2026-12-12 runs (G9 generated 300 boards in about one second).

## 18. Known limitations

1. **Test plan wording differs from the page.** Plan B6 expects "MYSTERY SOLVED" and a list of collected clues; the page says "You escaped the mansion! Final score 34…" and shows a count ("3 of 3"). Plan B9 expects "Detective's Journal"; the page button says "Get a hint". Browser checks follow the page. **Decide:** change the plan, or the page.
2. **Difficulty band not playtested.** The 14–22 cost band is my design choice. It has not been tried by players or checked with the facilitator.
3. **Before the first game, the page shows the classic board.** A player who opens the page sees the fixed layout until they press New game. This is a preview and is not a game. **Decide:** keep it, or show an empty board until New game.
4. **The hint `success` mode is simulated.** It is a deterministic stand-in for a model. It chooses only among legal moves.
5. **Generated-board screens are partial.** No generated-board win, locked-door or loss screenshot in either package. The win path is tested by H18 over HTTP.
6. **R5 telemetry was not run inside the container.**
7. **R7 rollback was not re-run on 2026-12-12 or 2026-12-14**, and it tests a release-label change only, not a rules or schema upgrade.
8. **Browser tests are headless Chromium only.**
9. **Local Podman only.** No Argo CD, Git remote or classroom Service.
10. **The supplied course integration was built for the 3×3 game.** This project's Mansion checks and release wrapper are P5-owned. The brief requires a facilitator-prepared adapter for an alternative game.
11. **Git history still contains the 3×3 code.** It was not rewritten.
12. **SQLite database files** from earlier runs are under `pipeline-logs/*/data/` and in the scratch folders. They are gitignored and not committed.
13. **Session IDs are visible in some screenshots.** They are local test-game IDs.
14. **Hint success mode is simulated.** It is a deterministic stand-in for a model, not an AI. It chooses only among legal moves. Nothing in this evidence shows a real model.
15. **The running game's database holds test sessions from today.** While testing hints and checking the classic route on the running game (port 5970), sessions were created in its database (`work/e2e-20261213/e2e.db`). No existing row was changed, and the capture for this package used a separate database.
16. **The route-cost band (14–22) is a design choice.** It has not been playtested or approved by the facilitator.

## 19. Facilitator approval and human status

**PENDING FACILITATOR APPROVAL.** No facilitator has approved Haunted Mansion as an alternative game. The brief requires a facilitator-prepared adapter. Nothing in this report says otherwise.

Human items (**PENDING HUMAN ACTION**): team details, individual contributions, second-learner review, three hint-quality judgements, individual demonstrations, peer replay. See [SUBMISSION-CHECKLIST.md](SUBMISSION-CHECKLIST.md).

Documents updated in this pass to match the generated board: [API-CONTRACT-MANSION.md](API-CONTRACT-MANSION.md) (layout, `previousSessionId`, the `board` field), [../README.md](../README.md) (New game paragraph), [PLANNING.md](PLANNING.md) (the winning route is the classic board's), this report, [../evidence/EVIDENCE-INDEX.md](../evidence/EVIDENCE-INDEX.md), [../evidence/mansion-only/README.md](../evidence/mansion-only/README.md) and [../evidence/mansion-only/SCREENSHOT-INDEX.md](../evidence/mansion-only/SCREENSHOT-INDEX.md). [ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md) already says it is superseded.

## 20. Ready for manual testing

**Yes, with the limitations in section 18.** The build is clean, every automated check passes, and the screenshots show the expected behaviour on both kinds of board.

**Hint button shows HINT_UNAVAILABLE on a manually started game (found 2026-12-14).** The API started without `HINT_URL` calls `http://127.0.0.1:5056` by default (`Api/HintClient.cs`). If nothing listens there, every hint returns 503 `HINT_UNAVAILABLE`. Fix without restarting the API: start the hint service on port 5056 (`HINT_MODE=success node hint-server/server.mjs` in `source/`). Confirm with `curl http://127.0.0.1:5056/healthz`, which returns `Healthy`. Or set `HINT_URL` on the API when starting it.

**Starting the API from the wrong folder shows a 404 page.** Start it from the `Api` folder, as noted in section 17 (item 10). The API's startup log warns `The WebRootPath was not found` when this happens.

To test by hand from `projects/p5/source/` (use a new database; quote the path because it contains a space):

1. Build: `dotnet build Academy.slnx -c Release`.
2. Hint service on a free port (5922 here; port 5921 is still held by an earlier manual hint service): `HINT_PORT=5922 HINT_MODE=success node hint-server/server.mjs`.
3. Migrate a new database: `STORE=sqlite GAME_DB=<new file> dotnet Api/bin/Release/net10.0/Api.dll --migrate`.
4. Start the API **from the `Api` folder** (otherwise the page is not found): `cd Api && STORE=sqlite GAME_DB=<same file> HINT_URL=http://127.0.0.1:5922 dotnet bin/Release/net10.0/Api.dll --urls http://127.0.0.1:5920`.
5. Open `http://127.0.0.1:5920/`. Press **New game** several times; each game shows a new arrangement. Refresh the page; the same game returns. Paste an earlier session ID into **Load**; its arrangement returns.

## 21. Final conclusion

On the current working tree (2026-12-14), the Mansion-only project builds without warnings, and passes its rules, generator, independent-verifier, real-click browser, HTTP, hint-service, rehearsal, persistence, schema, legacy-row, retired-row, hint-failure and telemetry checks, all with exit code 0. The generated-board feature gives a new valid arrangement on each New game. The 25 boards checked in this pass each have a winning route within the budget, with cheapest cost 14–22.

The evidence package is complete for what was run. The screenshot set has 24 genuine images, but it does not show generated-board wins, doors or losses (section 18).

The submission is **not complete**. Open items: the changes are uncommitted and await the team's approval; facilitator approval; human items; classroom integration; container-level telemetry; R7 rollback on this code; and the instructor's decisions on the test-plan wording and on the classic preview (section 18).

## Appendix: changed files (working tree on `haunted-mansion`, uncommitted)

Modified tracked files (21):

- `Api/Boards.cs`, `Api/Contracts.cs`, `Api/GameDb.cs`, `Api/Routes.cs`, `Api/wwwroot/mansion.js`
- `Tests.Mansion/Program.cs`, `Tests.Mansion/Tests.Mansion.csproj`
- `checks/browser/mansion.mjs`, `checks/browser/mansion-hint-down.mjs`
- `checks/mansion_hint_contract_check.py`, `checks/mansion_hint_failure_check.py`, `checks/mansion_rehearse.py`, `checks/mansion_restart_check.py`, `checks/mansion_retired_row_check.py`, `checks/mansion_schema_check.py`, `checks/mansion_telemetry.py`
- `docs/API-CONTRACT-MANSION.md`, `docs/PLANNING.md`, `docs/ACCEPTANCE-REPORT.md` (superseded note, from the evidence task)
- `README.md`
- `evidence/EVIDENCE-INDEX.md`

New files and folders (16):

- `Rules/MansionBoardGenerator.cs`, `Rules/MansionBoardDocument.cs`, `Rules.Mansion.Tests/MansionGeneratorTests.cs`
- `checks/browser/mansion-screenshots-generated.mjs`, `checks/browser/mansion-screenshots.mjs`, `checks/mansion_legacy_row_check.py`
- `docs/FINAL-ACCEPTANCE-REPORT.md`
- `evidence/mansion-only/README.md`, `evidence/mansion-only/SCREENSHOT-INDEX.md`
- `evidence/mansion-only/historical/review-20261212/` (2026-12-12 pass: logs and result JSON)
- `evidence/mansion-only/historical/screenshots/generated-board/` and `evidence/mansion-only/historical/screenshots/classic-compat/` (2026-12-12 captures; the top-level `screenshots/` is the 2026-12-11 set)
- Added in the 2026-12-14 pass: `checks/browser/mansion-evidence-capture.mjs`; `evidence/mansion-only/screenshots/current-20261214/` (24 PNG, manifest, run log); `evidence/mansion-only/final-verification-20261214/` (status, logs, result files)
- Folders from the earlier evidence task, not changed in this pass: `evidence/mansion-only/api/`, `build/`, `database/`, `historical/final-rerun-20261211/`, `historical/rules/`

Git status at the end of the 2026-12-14 pass: 22 modified tracked files and 18 untracked entries. The 22nd modified file is `docs/SUBMISSION-CHECKLIST.md`, whose technical-checks section now quotes the 2026-12-14 results. The 2026-12-14 pass also changed `docs/API-CONTRACT-MANSION.md` (its opening paragraph now says that each session has its own arrangement); that file was already on the list. The untracked entries are the list above plus the new capture script and the new evidence folders. Nothing was staged, committed or pushed.

Not changed: `main` (`eb484cc`), `assets/integrated-release/`, `run.py`, `release.py`, `w5lib.py`, the retained database, the two R7 images, all other pods and endpoints.
