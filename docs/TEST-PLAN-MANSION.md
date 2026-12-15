# Test plan: Haunted Mansion Mystery (Phase 3 draft, branch `haunted-mansion`)

Written for: the project owner and reviewer. **Status: executed.** The tests in this plan were written and run; results are in [FINAL-ACCEPTANCE-REPORT.md](FINAL-ACCEPTANCE-REPORT.md) and the evidence index. The rows below are the original plan, kept as written. Where the page differs from a row, see section 9.

Rule: write each new test first
unchanged and must keep passing.

## Layers

| Layer | Tool | Where (current paths, 2026-12-14) | Original plan wording (historical) |
|---|---|---|---|
| Game API | ASP.NET Core minimal API, EF Core SQLite | `Api/` (hint client in `Api/HintClient.cs`) | not in original layers |
| Hint service | Node, `node --test` | `hint-server/` (`server.mjs`, `test/contract.test.mjs`) | not in original layers |
| Rules unit tests | xUnit | `Rules.Mansion.Tests/` (`MansionRulesTests.cs`, `MansionGeneratorTests.cs`) | `Rules.Tests/` (new `MansionRulesTests.cs`) |
| HTTP integration | the supplied runner, Mansion block | `Tests.Mansion/` (`Program.cs`) | `Tests/Program.cs` (new mansion block) |
| Persistence and legacy data | xUnit + runner | `Rules.Mansion.Tests/`, `Tests.Mansion/`, plus `checks/mansion_legacy_row_check.py`, `checks/mansion_retired_row_check.py`, `checks/mansion_schema_check.py` | `Rules.Tests/`, `Tests/` |
| Hint failure matrix | Python driver | `checks/mansion_hint_failure_check.py`, `checks/mansion_hint_contract_check.py` | `checks/hint_failure_check.py` (extend for mansion envelope) |
| Browser | Playwright (Chromium) | `checks/browser/` (`mansion.mjs`, `mansion-hint-down.mjs`, `mansion-evidence-capture.mjs`) | `checks/browser/` (new mansion scenarios) |
| Release, telemetry, restart | supplied `run.py` / `release.py` (not in this repository; unchanged) plus existing checks | `checks/mansion_telemetry.py`, `checks/mansion_restart_check.py`, `checks/mansion_rollback_check.py` (rollback NOT RUN in the final pass) | release and deployment |

The "Original plan wording" column is kept as written at planning time. The paths in the "Where" column are the ones that exist now.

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
| P1 | NOT APPLICABLE: the reference game is retired in this release. Replaced by the retired-row check: `checks/mansion_retired_row_check.py` (a stored `reference` row gives 410 `BOARD_RETIRED`, unchanged) | 10/10 checks in `evidence/mansion-only/checks/retired-row/` |
| P2 | NOT APPLICABLE: no reference gameplay remains to keep unchanged. The Mansion suites (H, J, U, B) are the regression set | see `docs/ACCEPTANCE-REPORT.md` section 3 |
| P3 | Mansion session survives application restart (`serve` twice on one DB) | original session ID, every field equal |
| P4 | Migration check | no new EF migration is added to `Api/Migrations/`; the `Sessions` table columns stay `SessionId, BoardId, StateJson` (checked by reading the schema from SQLite after `--migrate`) |
| P5 | Failed write does not corrupt stored mansion state | last confirmed JSON readable and equal |

## 4. Hint (Detective's Journal) tests

Expected failure (before implementation): the hint server only handled the 3×3 board. This is no longer true. The hint service now chooses only among the directions the API sends for each board, and it holds no board rules (decision C in section 8).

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
| B11 | Replaced in the Mansion-only release: the root address opens the Haunted Mansion page, draws 25 tiles and no other game board (the reference scenarios were removed with the reference page) | 3 checks, see `evidence/mansion-only/rehearsal-*/browser-mansion.log` |
| B12 | Narrow layout (360 px) | no horizontal scroll; board fits |
| B13 | Hidden information | none: the whole map is visible by design |
| B14 | Ghosts visible before any encounter | both ghosts drawn at (2,3) and (4,2) on a new game; legend shows the penalty values |

B6, B7 and B9 differ from the page. Section 9 records the actual page text. The rows above are kept as written.

## 6. Release, telemetry and restart (P5 integration)

| # | Check | Expected |
|---|---|---|
| R1 | NOT APPLICABLE: the reference rehearsal was retired with the reference game. The Mansion rehearsal is R2 | see (legacy 3×3 record, removed 2026-12-14) (historical) |
| R2 | Mansion rehearsal (new scenario, supplied checker extended) | PASS in all three modes |
| R3 | NOT APPLICABLE: there is no reference known-good image in this release. The Mansion known-good image is a separate, still-pending step (see ACCEPTANCE-REPORT) | historical: (legacy 3×3 record, removed 2026-12-14) |
| R4 | `release/p5_release.py check --board mansion-5x5` (Mansion check only; the reference check was removed) | PASS in `evidence/mansion-only/release-workflow/` |
| R5 | Telemetry: one accepted and one failed action | requestId in Grafana, status 500, outcome rejected |
| R6 | Stop and restart with retained database | same mansion session, every field equal |
| R7 | Rollback to known-good | stored mansion data still readable. **NOT RUN** in the Mansion-only release: needs a Mansion known-good image and a second candidate (see `docs/ACCEPTANCE-REPORT.md`, section 5) |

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

## 9. Discrepancy note: plan wording and the page (2026-12-14)

The browser tests check the page as it is. The original plan wording is kept in this table unchanged, so the difference is visible. The page text below was checked against `Api/wwwroot/mansion.html`, `Api/wwwroot/mansion.js` and `checks/browser/mansion.mjs`.

| Row | Original plan wording (kept as written) | Actual page (verified) | Where the check is | Resolution |
|---|---|---|---|---|
| B6 | "MYSTERY SOLVED" screen, final score 34, collected clues listed, New game button | Win panel: "You escaped the mansion! Final score 34, with 4 moves to spare. Choose New game to play again." Collected clues are shown as a count ("3 of 3"), not a list. The New game button is present. The text "MYSTERY SOLVED" does not appear anywhere in the page. | `checks/browser/mansion.mjs` line 253 checks "You escaped the mansion" and "Final score 34" | The page is the reference for browser tests. The wording above is documented here as the actual UI. |
| B7 | "CASE FAILED" with reason, restart button | Failure panel: "Case failed: you ran out of moves (score N)." The restart control is New game. The text "CASE FAILED" (capitals) does not appear. | `checks/browser/mansion.mjs` line 271 checks "Case failed" and "ran out of moves" | The page is the reference. Wording and restart control documented here. |
| B9 | Journal (hint) success, timeout, unavailable: messages shown; "Detective's Journal" | The hint button is labelled "Get a hint". The hint appears in the hint area (for example "Try east: Simulated model: east moves you closer to the key."). The text "Detective's Journal" does not appear. The unavailable message ("The hint service is unavailable. The game is unchanged.") is checked by `checks/browser/mansion-hint-down.mjs`. | `checks/browser/mansion.mjs` (hint source check) and `checks/browser/mansion-hint-down.mjs` | The page is the reference. "Get a hint" is the actual name of the control. |

Also checked and consistent with the page: B5 ("moves down by 3"). A ghost step costs one move and the penalty costs two, so moves drop by 3 and the score drops by 5.

Decision: this note resolves the wording difference for the browser tests. The rows above are not edited. If you prefer the plan wording to be the reference, the page and the browser checks would need changing; that is not part of this note.
