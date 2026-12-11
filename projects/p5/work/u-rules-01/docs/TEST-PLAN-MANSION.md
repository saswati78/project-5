# Test plan: Haunted Mansion Mystery (Phase 3 draft, branch `haunted-mansion`)

Written for: the project owner and reviewer. **Status: DRAFT, awaiting approval.** No tests have been written or run yet.

Rule: write each new test first and record its expected failure. Then implement. Existing `reference` tests stay
unchanged and must keep passing.

## Layers

| Layer | Tool | Where |
|---|---|---|
| Rules unit tests | xUnit | `Rules.Tests/` (new `MansionRulesTests.cs`) |
| HTTP integration | the supplied runner | `Tests/Program.cs` (new mansion block) |
| Persistence and legacy data | xUnit + runner | `Rules.Tests/`, `Tests/` |
| Hint failure matrix | Python driver | `checks/hint_failure_check.py` (extend for mansion envelope) |
| Browser | Playwright (Chromium) | `checks/browser/` (new mansion scenarios) |
| Release, telemetry, restart | supplied `run.py` / `release.py` plus existing checks | release and deployment |

## 1. Rules unit tests (xUnit)

Expected failure before implementation: "mansion board not found / rule not defined".

| # | Test | Expected |
|---|---|---|
| U1 | Initial state of `mansion-5x5` | position (0,4), 26 moves, score 0, status playing, no key, door closed |
| U2 | Board has 25 cells, 3 clues, 1 key, 2 ghosts, 1 door, 1 exit | counts match §2 of the API contract |
| U3 | Move into an open cell | position changes, one move charged |
| U4 | Move off the board edge | rejected `ILLEGAL_ACTION`, state unchanged, no charge |
| U5 | Move into a wall | rejected `ILLEGAL_ACTION`, state unchanged, no charge |
| U6 | Move into the door without key | rejected `DOOR_LOCKED`, state unchanged, no charge |
| U7 | Pick up key | `hasKey` true, +5 score, `"key"` in collected, once only |
| U8 | Move into the door with key | door opens, one move charged, `doorOpen` true |
| U9 | Pick up each clue | +10 each, id added once; revisiting a clue gives no points |
| U10 | Move into exit with fewer than 3 clues | rejected `EXIT_LOCKED`, no charge |
| U11 | Move into exit with all clues but no key (artificial board, wall at (4,1) absent) | rejected, status not won. Proves the key rule is in the rules, not only in the map |
| U12 | Win on exit with 3 clues and key | status won, bonus = remaining moves |
| U13 | Budget reaches 0 without win | status lost |
| U14 | Action after won or lost | rejected `GAME_COMPLETE`, state unchanged |
| U15 | **Ghost A, first encounter** | +2 moves extra, −5 score, id in `ghostsEncountered` |
| U16 | **Ghost A, revisit** (leave and re-enter) | one move only, no penalty, score and moves unchanged after the first encounter |
| U17 | **Ghost B, first encounter** | +2 moves extra, −5 score |
| U18 | **Ghost B, revisit** | one move only, no penalty |
| U19 | Ghost penalty never sets status lost by itself | with moves remaining > 0, status stays playing |
| U20 | **Ghost B optional:** winning route that never enters (4,2) | status won; score 34; 22 moves used; 4 left |
| U21 | **Route that encounters both ghosts once each** (A once, B once) | each ghost adds +2 moves and −5 score exactly once; the expected move and score totals are written into the test and checked by the design script before the test is committed |
| U22 | Official winning route (20 steps, Ghost A once) | status won, moves left 4, score 34 |
| U23 | Revisit Ghost A twice after one penalty | penalty applied exactly once across all visits |
| U24 | Journal hint direction is legal from stored state | never a wall, edge or locked door |

## 2. HTTP integration tests (supplied runner)

Expected failure: `400 INVALID_REQUEST` or `NOT_FOUND` for `mansion-5x5` before implementation.

| # | Test | Expected |
|---|---|---|
| H1 | `POST /api/sessions` `mansion-5x5` | 201, envelope equal to U1 |
| H2 | `GET /api/boards/mansion-5x5` | 200, board per API §2 |
| H3 | Full winning route through HTTP (20 actions) | final 200 envelope `status:won`, score 34, moves 4 |
| H4 | Subsequent GET equals last envelope | equal |
| H5 | Wall move | 409 `ILLEGAL_ACTION`, `requestId`, GET unchanged |
| H6 | Door without key | 409 `DOOR_LOCKED`, `requestId`, GET unchanged |
| H7 | Exit early | 409 `EXIT_LOCKED`, `requestId`, GET unchanged |
| H8 | Malformed JSON and unknown direction | 400 `INVALID_REQUEST`, GET unchanged |
| H9 | Move after win | 409 `GAME_COMPLETE`, GET unchanged |
| H10 | Losing sequence until budget 0 | 200 `status:lost`; next move 409 `GAME_COMPLETE` |
| H11 | Ghost A first encounter then revisit via HTTP | second visit costs one move, no penalty |
| H12 | Ghost B encounter via HTTP | penalty applied once |
| H13 | Route avoiding Ghost B via HTTP | win with score 34 |
| H14 | Save failure on a mansion move (`X-Training-Failure`) | 500 `SAVE_FAILED`, GET equals last confirmed state |
| H15 | Unknown board id | 404 `NOT_FOUND` |
| H16 | Session load after restart (same DB) | identical envelope |

## 3. Persistence and legacy compatibility

Expected failure: legacy row fails to deserialize or new fields missing.

| # | Test | Expected |
|---|---|---|
| P1 | A `reference` `StateJson` written by `main` (no new fields) loads | 200, `hasKey` false, `doorOpen` false, `ghostsEncountered` [] |
| P2 | `reference` gameplay unchanged after the change | the existing supplied HTTP runner and fixture tests pass unchanged |
| P3 | Mansion session survives application restart (`serve` twice on one DB) | original session ID, every field equal |
| P4 | Migration check | no new EF migration is added to `Api/Migrations/`; the `Sessions` table columns stay `SessionId, BoardId, StateJson` (checked by reading the schema from SQLite after `--migrate`) |
| P5 | Failed write does not corrupt stored mansion state | last confirmed JSON readable and equal |

## 4. Hint (Detective's Journal) tests

Expected failure: hint server still computes permitted moves for 3×3 only.

| # | Test | Expected |
|---|---|---|
| J1 | Success (mode `success`) on mansion | 200, `source: model`, legal direction, stored state unchanged |
| J2 | Timeout (mode `timeout`) | 200, `source: fallback`, legal direction |
| J3 | Validation failure (mode `validation`) | 200, `source: fallback` |
| J4 | Service stopped | 503 `HINT_UNAVAILABLE`, state unchanged |
| J5 | Malformed reply | 503 `HINT_UNAVAILABLE` (not 500) |
| J6 | Envelope suggests a wall or locked door | 503 `HINT_UNAVAILABLE` (contract check) |
| J7 | Hint when game is won or lost | `hint: null`, `source: fallback` |

## 5. Browser tests (Playwright)

Expected failure: page does not render 5×5, no journal, no victory screen.

| # | Scenario | Checks |
|---|---|---|
| B1 | New game (mansion) | 5×5 grid (25 cells), detective visible at (0,4), stats show 26 moves |
| B2 | Movement | each direction updates position and moves left |
| B3 | Blocked moves | wall and door show clear messages; display and GET unchanged |
| B4 | Clue and key | clue icon disappears on pickup; score updates; key collected |
| B5 | Ghost A encounter | message shown; moves down by 3; second visit no extra penalty |
| B6 | Full win | "MYSTERY SOLVED" screen, final score 34, collected clues listed, New game button |
| B7 | Failure | budget reaches 0: "CASE FAILED" with reason, restart button |
| B8 | Disabled controls after completion | all four move buttons disabled |
| B9 | Journal (hint) success, timeout, unavailable | messages shown; state never changes |
| B10 | Reload restore (mansion) | session restored after refresh |
| B11 | Reference board unchanged | existing `completion`, `reload`, `hint-unavailable`, `layout` scenarios still pass |
| B12 | Narrow layout (360 px) | no horizontal scroll; board fits |
| B13 | Hidden information | none: the whole map is visible by design |
| B14 | Ghosts visible before any encounter | both ghosts drawn at (2,3) and (4,2) on a new game; legend shows the penalty values |

## 6. Release, telemetry and restart (P5 integration)

| # | Check | Expected |
|---|---|---|
| R1 | `run.py rehearse --hint-mode {success,validation,timeout}` on `reference` | unchanged PASS |
| R2 | Mansion rehearsal (new scenario, supplied checker extended) | PASS in all three modes |
| R3 | `release.py pipeline` | known-good on `main`; mansion candidate on branch |
| R4 | `release.py check` | must be updated: it currently expects the reference East move. Documented change |
| R5 | Telemetry: one accepted and one failed action | requestId in Grafana, status 500, outcome rejected |
| R6 | Stop and restart with retained database | same mansion session, every field equal |
| R7 | Rollback to known-good | stored mansion data still readable |

## 7. Order of work (after approval)

1. Write U1–U24 (fail), then implement rules.
2. Write H1–H16 (fail), then API and board registry.
3. Write P1–P5 (fail for legacy), then persistence defaults.
4. Write J1–J7 (fail), then hint change.
5. Write B1–B13 (fail), then frontend.
6. Run R1–R7 and record evidence on the branch.

## 8. Approved decisions (recorded)

- A: wall at (4,1) approved. Test U11 and H7 check the exit cannot be reached without the key.
- B: the door needs the key. Entering without it is rejected with no move consumed (U6, H6, B3).
- C: C# is the single source of truth. Hint tests J1–J7 check the hint service only chooses from the server's permitted list. Tests on the old `treasure-rules.mjs` are removed for the mansion board, and the `reference` hint tests stay.
- D: ghost locations are visible from the start. Added test B14: before any encounter, all ghosts are drawn on the 5×5 grid, with labels for both.
