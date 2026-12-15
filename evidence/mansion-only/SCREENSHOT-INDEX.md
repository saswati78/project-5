# Screenshot index: Haunted Mansion Mystery (5×5)

Written for: the instructor, to find each screenshot and check it against its data.

## Which set is which

| Folder | Board | Images | Captured | Script | Purpose |
|---|---|---|---|---|---|
| [screenshots/current-20261214/](screenshots/current-20261214/) | **Current package.** Generated boards, classic route, gameplay, hint, completion, API, persistence | 24 PNG + [manifest](screenshots/current-20261214/screenshot-manifest.json) and [run log](screenshots/current-20261214/capture-run.log) | 2026-12-14 | `checks/browser/mansion-evidence-capture.mjs` | **Use this one.** Covers every item requested for the 2026-12-14 evidence pass |
| [historical/screenshots/generated-board/](historical/screenshots/generated-board) | **Generated** (2026-12-12 set) | 8 PNG + [manifest](historical/screenshots/generated-board/screenshot-manifest.json) | 2026-12-12 | `checks/browser/mansion-screenshots-generated.mjs` | Earlier. Kept unchanged |
| [historical/screenshots/classic-compat/](historical/screenshots/classic-compat) | **Classic** (fixed layout, `layout: "classic"`) | 13 PNG + [manifest](historical/screenshots/classic-compat/screenshot-manifest.json) | 2026-12-12 | `checks/browser/mansion-screenshots.mjs` | Compatibility: the fixed board and its scripted route still behave as before |
| [historical/screenshots/top-level-2026-12-11/](historical/screenshots/top-level-2026-12-11/) (moved from the top level of `screenshots/`) | Classic | 13 PNG + manifest | 2026-12-11, HEAD `9ff5455`, before the generated-board feature | `checks/browser/mansion-screenshots.mjs` (earlier version) | **Historical.** Kept unchanged. Superseded by `classic-compat/` |

Generated-board images show a board that differs from run to run. Their values are checked against the board the server stored for each session, not against fixed coordinates.

## How these were captured

- Server: a local API and hint service started for this run only. The database was a new file in a scratch folder. Hint mode `success` (simulated model).
- Every state was reached by clicking the page's real controls. No DOM or text was edited.
- Each image was checked by script: the tiles against the stored board, and the position, moves left and score shown against `GET /api/sessions/{id}`. Both scripts reported `ALL VALUES AS EXPECTED`, and `unexpectedValues` is empty in both manifests.
- **Looked at by eye:** generated `G01`, `G03`, `G05`, `G06`, `G07`, `G08`; classic `09`, `11`. The other images were checked by script only. Open them before relying on the picture alone.
- Session IDs appear in the "Session" field. They are local test-game IDs, not credentials.

## Current package, 2026-12-14 (`screenshots/current-20261214/`)

Folders: `generated-board/`, `gameplay/`, `scoring/`, `hint-service/`, `game-completion/`, `api/`, `persistence/`, `not-captured/`.

**How these were captured.** The script `checks/browser/mansion-evidence-capture.mjs` drives the page in headless Chromium with real clicks and reads the values from the page. Each value is checked against the server (`GET /api/sessions/{id}`) or against the step-by-step rules for the classic route. The run log records 50 expectations, all PASS, and 0 unexpected console messages. Five console errors were the deliberately refused moves (HTTP 409), and one 404 was the deliberate unknown-session request.

- **Server.** A separate instance of the same Release build, on port 5980, with a new scratch database (`work/e2e-20261214/capture.db`). The running game on port 5970 and its database were not used for capture. The hint service on port 5056 (success mode, simulated) was shared.
- **Opened by eye.** `01-initial-game-screen`, `09-ghost-encounter-penalty`, `14-locked-door-rejected`, `11-game-won`.
- **Expected values for the first screen.** Before any game, the page shows a classic board preview with `-` in every value and the move buttons disabled. The first version of the script expected `(0,4)` there. That expectation was wrong; the screenshot showed the page was correct. The expectation was corrected, and the run was repeated.
- Session IDs are local test-game IDs, not credentials.

**Classic route.** Gameplay and scoring shots use the 20-step official route (`E E W N N W N N E W S S E S E E N N N E`) on a classic session. Expected values per step come from the rules: move cost 1; ghost A -2 moves and -5 score; key +5; clue +10; win bonus = moves left.

**Generated boards.** Three New game boards differ from each other. Board 3's first move (north) landed on a ghost, so its score is -5 and moves 23 after that move. That is the correct penalty, and the manifest records it.

| File | What it shows | Session | Result |
|---|---|---|---|
| [generated-board/01-initial-game-screen.png](screenshots/current-20261214/generated-board/01-initial-game-screen.png) | Before any New game: classic preview, values `-`, move controls disabled | — | PASS |
| [generated-board/02-generated-board-1.png](screenshots/current-20261214/generated-board/02-generated-board-1.png) | Generated board 1 after New game | `c37b5b4f…` | PASS |
| [generated-board/03-generated-board-2.png](screenshots/current-20261214/generated-board/03-generated-board-2.png) | Generated board 2 after New game (different arrangement) | `dbe57380…` | PASS |
| [generated-board/04-generated-board-3.png](screenshots/current-20261214/generated-board/04-generated-board-3.png) | Generated board 3 after New game (different arrangement) | `ccba8592…` | PASS |
| [generated-board/05-generated-board-position-and-stats.png](screenshots/current-20261214/generated-board/05-generated-board-position-and-stats.png) | Board 3 after one legal move (north, onto a ghost): position, moves and score match the API | `ccba8592…` | PASS |
| [gameplay/06-player-movement-east.png](screenshots/current-20261214/gameplay/06-player-movement-east.png) | First move east on the classic route: 25 moves, score 0 | `38a8141d…` | PASS |
| [scoring/07-key-collected.png](screenshots/current-20261214/scoring/07-key-collected.png) | Key collected: 24 moves, score 5 | `38a8141d…` | PASS |
| [scoring/08-clue-collected.png](screenshots/current-20261214/scoring/08-clue-collected.png) | Clue 2 collected: 20 moves, score 15 | `38a8141d…` | PASS |
| [gameplay/09-ghost-encounter-penalty.png](screenshots/current-20261214/gameplay/09-ghost-encounter-penalty.png) | Ghost A first entry: 9 moves, score 20 (penalty applied) | `38a8141d…` | PASS |
| [scoring/10-clue-3-after-ghost.png](screenshots/current-20261214/scoring/10-clue-3-after-ghost.png) | Clue 3 collected after the penalty: 8 moves, score 30 | `38a8141d…` | PASS |
| [game-completion/11-game-won.png](screenshots/current-20261214/game-completion/11-game-won.png) | Escape: win panel, score 34, 4 moves left | `38a8141d…` | PASS |
| [game-completion/12-game-won-controls-disabled.png](screenshots/current-20261214/game-completion/12-game-won-controls-disabled.png) | After the win: move controls and hint disabled | `38a8141d…` | PASS |
| [gameplay/13-ghost-a-penalty-before-door.png](screenshots/current-20261214/gameplay/13-ghost-a-penalty-before-door.png) | Before the door: ghost penalty taken, clue 3 not yet, key not held; 18 moves, score 5 | `67d5309b…` | PASS |
| [gameplay/14-locked-door-rejected.png](screenshots/current-20261214/gameplay/14-locked-door-rejected.png) | Locked door refused: `DOOR_LOCKED`, 18 moves and score 5 unchanged | `67d5309b…` | PASS |
| [gameplay/15-invalid-move-wall-rejected.png](screenshots/current-20261214/gameplay/15-invalid-move-wall-rejected.png) | Move north into a wall: `ILLEGAL_ACTION`, nothing changed | `011d3d74…` | PASS |
| [gameplay/16-invalid-move-edge-rejected.png](screenshots/current-20261214/gameplay/16-invalid-move-edge-rejected.png) | Move south off the board: `ILLEGAL_ACTION`, nothing changed | `011d3d74…` | PASS |
| [hint-service/17-hint-service-response.png](screenshots/current-20261214/hint-service/17-hint-service-response.png) | Get a hint: simulated legal hint shown; 26 moves and score 0 unchanged | `011d3d74…` | PASS |
| [game-completion/18-game-over.png](screenshots/current-20261214/game-completion/18-game-over.png) | 26-move budget used up: lost, 0 moves, controls disabled | `499ecd91…` | PASS |
| [game-completion/19-new-game-after-game-over.png](screenshots/current-20261214/game-completion/19-new-game-after-game-over.png) | New game after game over: new session at (0,4), 26 moves | `8a661694…` | PASS |
| [api/20-api-session-response-generated-board.png](screenshots/current-20261214/api/20-api-session-response-generated-board.png) | Real `GET /api/sessions/{id}` response for generated board 1 | `c37b5b4f…` | PASS |
| [api/21-api-error-response-not-found.png](screenshots/current-20261214/api/21-api-error-response-not-found.png) | Real error response for an unknown session: `NOT_FOUND` with request ID | `no-such-…` | PASS |
| [persistence/22-refresh-restores-generated-board.png](screenshots/current-20261214/persistence/22-refresh-restores-generated-board.png) | After reload: board 3 restored with the same arrangement, moves and score | `ccba8592…` | PASS |
| [persistence/23-load-earlier-session-restores-board.png](screenshots/current-20261214/persistence/23-load-earlier-session-restores-board.png) | Loading board 1 after boards 2 and 3: its original arrangement is restored | `c37b5b4f…` | PASS |
| [persistence/24-win-state-restored-after-reload.png](screenshots/current-20261214/persistence/24-win-state-restored-after-reload.png) | Won classic session reloaded: win state and score 34 restored | `38a8141d…` | PASS |

**Not captured in this package** (each has a file in `not-captured/`):

- **Generated-board win, locked door and loss.** The capture script drives the classic route, so these are shown on the classic board only. The generated-board win path is tested over HTTP (H18).
- **API request with an unknown layout (400).** A browser page cannot send that POST. The response is covered by the API verifier.
- **Hint-service response on its own.** The hint service only accepts requests from the API. The hint is shown through the page (`17`).

## Generated board (`historical/screenshots/generated-board/`, 2026-12-12 set, earlier)

The arrangement is identified by `arrangementHash`: a short fingerprint of the board the server stored. Equal hashes mean the same arrangement.

| File | Shows | Values on the page (checked against the stored state) | Arrangement hash | How captured |
|---|---|---|---|---|
| [G01-generated-new-game.png](historical/screenshots/generated-board/G01-generated-new-game.png) | First New game | (0,4); 26 moves; score 0; clues 0 of 3; key Not found; door Locked | `6f8342bf5df3db70` | Real click on New game |
| [G02-generated-second-new-game.png](historical/screenshots/generated-board/G02-generated-second-new-game.png) | Second New game | (0,4); 26 moves; score 0. Board differs from G01 | `9c723729f14cb1cd` | Real click on New game |
| [G03-generated-after-moves.png](historical/screenshots/generated-board/G03-generated-after-moves.png) | After three moves on the second game | (0,1); 23 moves; score 0. Message "Moved north." The moves were north, north, north: the first direction the server accepted each time | `9c723729f14cb1cd` | Real clicks (directions tried in N, E, S, W order; the first accepted one kept) |
| [G04-generated-after-refresh.png](historical/screenshots/generated-board/G04-generated-after-refresh.png) | Browser refreshed | Same session, same arrangement, same position as G03 | `9c723729f14cb1cd` | Browser reload |
| [G05-generated-third-new-game.png](historical/screenshots/generated-board/G05-generated-third-new-game.png) | Third New game | (0,4); 26 moves; differs from G01 and G02 | `9b99a02b268556be` | Real click on New game |
| [G06-generated-load-first-game.png](historical/screenshots/generated-board/G06-generated-load-first-game.png) | First game loaded by session ID | Same session as G01; same arrangement as G01; (0,4); 26 moves | `6f8342bf5df3db70` | Session ID typed into the Load box |
| [G07-generated-hint.png](historical/screenshots/generated-board/G07-generated-hint.png) | Hint on the loaded game | Hint "Try east: Simulated model: east moves you closer to the key." Moves 26 and score 0, unchanged | `6f8342bf5df3db70` | Real click on Get a hint |
| [G08-generated-refused-move.png](historical/screenshots/generated-board/G08-generated-refused-move.png) | South from (0,4), refused | HTTP 409 `ILLEGAL_ACTION`: "A wall or the edge of the mansion blocks that way. No move used."; (0,4); 26 moves. The North button is outlined because the pointer rests over it after the error box pushes the controls down (a hover highlight, not a move) | `6f8342bf5df3db70` | Real click on South |

The three New game boards (G01, G02, G05) have three different hashes. G03 and G04 are the same game after moves and after a refresh.

**Not captured for generated boards:** a generated-board win, a locked-door refusal and a loss. The screenshot script does not know a generated board's route. The win path for generated boards is tested through the HTTP suite (H18 plays the solver's route through the API and checks it ends `won`). The win, door and loss screens are on the classic board below.

## Classic board (`historical/screenshots/classic-compat/`)

These use the fixed layout and the fixed route, so the values are the approved reference values.

| File | Shows | Values on the page (checked against the stored state) | How captured |
|---|---|---|---|
| [01-mansion-initial-board.png](historical/screenshots/classic-compat/01-mansion-initial-board.png) | Initial classic board | (0,4); 26 moves; score 0; clues 0 of 3; key Not found; door Locked; ghosts 0 of 2 | Classic game created by the API, loaded through the Load box |
| [02-mansion-board-after-movement.png](historical/screenshots/classic-compat/02-mansion-board-after-movement.png) | Two valid moves (east, north) | (1,3); 24 moves; score 0 | Real clicks |
| [03-clue-collection.png](historical/screenshots/classic-compat/03-clue-collection.png) | Clue 2 collected at (0,2) | (0,2); clues 1 of 3; 18 moves; score 15 (key 5 + clue 10) | Real clicks: east, north, south, east, west, north, north, west |
| [04-key-collection.png](historical/screenshots/classic-compat/04-key-collection.png) | Key collected at (2,4) | (2,4); 22 moves; score 5; key Held | Real clicks: east, north, south, east |
| [05-ghost-encounter.png](historical/screenshots/classic-compat/05-ghost-encounter.png) | Ghost A at (2,3) | (2,3); 21 moves; score -5; ghosts 1 of 2; "A ghost! 2 moves and 5 score lost." | Real clicks: east, north, east |
| [06-hint-service.png](historical/screenshots/classic-compat/06-hint-service.png) | Hint in the ghost-encounter state | "Try south: Simulated model: south moves you closer to the key." Moves 21 and score -5 unchanged | Real click on Get a hint |
| [07-invalid-move.png](historical/screenshots/classic-compat/07-invalid-move.png) | North from the start (edge) | HTTP 409 `ILLEGAL_ACTION`; (0,4); 26 moves | Real click on North |
| [08-locked-door.png](historical/screenshots/classic-compat/08-locked-door.png) | Locked door without the key | HTTP 409 `DOOR_LOCKED`: "The door is locked. Find the key first. No move used."; (3,1); 18 moves; score 5 | Real clicks to (3,1), then north into the door |
| [09-game-won.png](historical/screenshots/classic-compat/09-game-won.png) | Official route completed | Win panel "You escaped the mansion! Final score 34, with 4 moves to spare."; (4,0); 4 moves; score 34; clues 3 of 3; key Held; door Open; controls disabled | Real clicks: the 20-step official route |
| [10-restart-game.png](historical/screenshots/classic-compat/10-restart-game.png) | New game after the win | (0,4); 26 moves; score 0; no outcome panel | Real click on New game |
| [11-game-over.png](historical/screenshots/classic-compat/11-game-over.png) | Out of moves | "Case failed: you ran out of moves (score 0)."; 0 moves; controls disabled | 26 moves east and west |
| [12-api-response.png](historical/screenshots/classic-compat/12-api-response.png) | Server response for the won session | JSON envelope of the won game (status `won`) | Chromium opened `GET /api/sessions/{id}` |
| [13-api-error-response.png](historical/screenshots/classic-compat/13-api-error-response.png) | Server error for an unknown session | HTTP 404 `NOT_FOUND` | Chromium opened `GET /api/sessions/no-such-session` |

## Earlier set (`screenshots/`, 2026-12-11, historical)

The 13 files now in `historical/screenshots/top-level-2026-12-11/` were captured on 2026-12-11 from HEAD `9ff5455`, before the generated-board feature, with the same classic board. Their manifest is `screenshots/screenshot-manifest.json`. They are kept unchanged. Use `classic-compat/` for the current capture.

## Screens not captured

| Planned file | Status | Reason |
|---|---|---|
| 14-database-session.png | NOT CAPTURED | A database file cannot be shown in a browser without exposing its contents. The schema is in [database/schema.txt](database/schema.txt). Session persistence is shown by the checks listed in [../EVIDENCE-INDEX.md](../EVIDENCE-INDEX.md). |
| 15-hint-service-status.png | NOT CAPTURED | The hint service has no status page. Its operation is shown by the hint screenshots and by the J4–J6 checks. |
| 16-container-running.png | NOT CAPTURED | Would need a terminal or Podman GUI screenshot. Container evidence is text logs in [release-workflow/](release-workflow/). |
| 17-release-pipeline.png | NOT CAPTURED | Pipeline results are JSON and logs in [release-workflow/](release-workflow/). |
| 18-rollback-verification.png | NOT CAPTURED | R7 results are JSON and logs in [r7-rollback/](r7-rollback/). |
| 19-telemetry-dashboard.png | NOT CAPTURED | The Grafana instance from an earlier pass requires a login. No credentials were used or sought. The R5 re-run's query results are in [historical/review-20261212/checks/](historical/review-20261212/checks). |
| 20-test-results.png | NOT CAPTURED | Test results are text logs in [historical/review-20261212/](historical/review-20261212). |

## Files in this folder

- `screenshots/current-20261214/`: 24 PNG, `screenshot-manifest.json` (per-image expected and actual values), `capture-run.log`. **Current.**
- `historical/screenshots/generated-board/`: 8 PNG and `screenshot-manifest.json` (2026-12-12, earlier).
- `historical/screenshots/classic-compat/`: 13 PNG and `screenshot-manifest.json` (2026-12-12, earlier).
- `screenshots/` (top level): the earlier 13 PNG and manifest (2026-12-11, historical), unchanged.
