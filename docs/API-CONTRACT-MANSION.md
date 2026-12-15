# API contract: Haunted Mansion Mystery (Phase 3 draft, branch `haunted-mansion`)

Written for: the project owner and the reviewer, before any backend code. **Status: DRAFT, awaiting approval.**
This release serves one board definition, `mansion-5x5`. Each session gets its own arrangement of that board: a new game is a random layout (default), and `layout: "classic"` gives the fixed approved layout. The 3x3 treasure-hunt board (`reference`) was removed from this release; see "Retired boards" below. The `reference` contract on `main` is historical.

## 1. Summary of changes

| Area | Existing (`main`) | New (`haunted-mansion`) | Compatible? |
|---|---|---|---|
| Board ids | `reference` only | `mansion-5x5` only (`reference` retired in this release) | Yes |
| Paths | `/api/boards/{id}`, `/api/sessions`, `/api/sessions/{id}`, `/actions`, `/hint`, `/health` | Same paths | Yes |
| Session envelope | `sessionId`, `boardId`, `state`, `id` | Same, plus `board`: the arrangement this game is played on. `state` gains fields | Yes (additive) |
| New game | Fixed board for every game | New random arrangement for every new game (`layout` defaults to `generated`); `layout: "classic"` gives the fixed board | Yes (additive; the default changes) |
| `GameState` | position, movesRemaining, score, collected, status | adds `hasKey`, `doorOpen`, `ghostsEncountered` | Yes (additive, defaults on read) |
| Action errors | 400, 404, 409 `ILLEGAL_ACTION` / `GAME_COMPLETE`, 500 `SAVE_FAILED` | adds 409 `DOOR_LOCKED`, 409 `EXIT_LOCKED` | Yes (new codes only) |
| Hint | forwards board and state; hint server computes permitted moves | hint service requests permitted moves from the C# server; it does not compute rules itself (approved) | Response shape unchanged |
| Storage | `Sessions(SessionId, BoardId, StateJson)` | same table; `StateJson` holds `{ "board": …, "state": … }`. Rows written before this change (bare state) are played on the classic board | No schema change |

Breaking for retired sessions only: a stored `reference` session now returns 410 `BOARD_RETIRED` (see below). Every `mansion-5x5` response keeps its fields and values.

## 2. Board resource: `GET /api/boards/mansion-5x5`

Returns 200 with the approved fixed board (the reference layout, `layout: "classic"`). A game's own arrangement is in its session envelope (`board`, section 3), and the page draws that one. Fields:

```json
{
  "id": "mansion-5x5",
  "name": "Haunted Mansion Mystery",
  "width": 5,
  "height": 5,
  "start": { "x": 0, "y": 4 },
  "walls": [ {"x":1,"y":1}, {"x":2,"y":0}, {"x":2,"y":1}, {"x":2,"y":2}, {"x":0,"y":3}, {"x":3,"y":4}, {"x":4,"y":1} ],
  "clues": [ {"id":"clue-1","x":1,"y":0,"value":10}, {"id":"clue-2","x":0,"y":2,"value":10}, {"id":"clue-3","x":3,"y":3,"value":10} ],
  "key": { "id": "key", "x": 2, "y": 4, "value": 5 },
  "doors": [ {"id":"door-1","x":3,"y":0} ],
  "ghosts": [ {"id":"ghost-a","x":2,"y":3,"penalty":{"moves":2,"score":5}},
              {"id":"ghost-b","x":4,"y":2,"penalty":{"moves":2,"score":5}} ],
  "exit": { "x": 4, "y": 0 },
  "initialMoves": 26,
  "winBonusPerMove": 1
}
```

Note: `{"x":4,"y":1}` is the approved wall (decision A, §8). Without it the exit can be reached without the key.

Unknown board: 404 `NOT_FOUND`, with `requestId`.

## 3. Session start: `POST /api/sessions`

Request: `{ "boardId": "mansion-5x5" }`, optionally `"layout"` and `"previousSessionId"`:

- `"layout": "generated"` (default): a new random arrangement for this game. Every call (every New game) gets its own board.
- `"layout": "classic"`: the fixed approved board of section 2. Used by the scripted tests.
- Any other `layout` value, or a non-text value: 400 `INVALID_REQUEST`.
- `"previousSessionId"` (optional, text): the session the player is leaving. A generated board is never the same layout as that session's board; the server draws again until it differs. An unknown ID, a session of another board, or a retired row is ignored and the game is still created. A non-text value: 400 `INVALID_REQUEST`.

`"reference"` returns 404 `NOT_FOUND` (the board is retired).

### Generated boards

The start is always (0,4). The API places, at random: 5 to 8 walls, three clues (10 each), the key (5), one locked door, two ghosts (A and B, each 2 moves and 5 score on first entry), and the exit. No two objects or walls share a cell, and no object sits on a wall or on the start. The board is kept only if the C# rules engine can solve it: the cheapest winning route (moves plus ghost penalties) costs between 14 and 22 moves (`MansionBoardGenerator.MinOptimalCost`, `MaxOptimalCost`). Scoring, the 26-move budget and every rule are unchanged.

The board is saved with the session, so loading the session later restores the same arrangement. A new game never changes an earlier session.

Response 201 with `Location` and the envelope (the `board` field is the document of section 2, for this game's arrangement):

```json
{
  "sessionId": "9f1c…",
  "boardId": "mansion-5x5",
  "state": {
    "position": { "x": 0, "y": 4 },
    "movesRemaining": 26,
    "score": 0,
    "collected": [],
    "hasKey": false,
    "doorOpen": false,
    "ghostsEncountered": [],
    "status": "playing"
  },
  "id": "9f1c…",
  "board": { "id": "mansion-5x5", "…": "the board document of section 2, for this game's own arrangement" }
}
```

`collected` holds ids of clues and the key

## 4. Move: `POST /api/sessions/{id}/actions`

Request: `{ "type": "move", "direction": "north" | "south" | "east" | "west" }`.

Success 200: the new envelope. Rejections never change the stored state.

| Situation | Status | `code` | Stored state |
|---|---|---|---|
| Malformed JSON, wrong `type`, unknown `direction` | 400 | `INVALID_REQUEST` | unchanged |
| Session not found | 404 | `NOT_FOUND` | n/a |
| Off the board, or into a wall | 409 | `ILLEGAL_ACTION` | unchanged, no move charged |
| Into the locked door without the key | 409 | `DOOR_LOCKED` | unchanged, no move charged |
| Into the exit before all three clues and the key | 409 | `EXIT_LOCKED` | unchanged, no move charged |
| Any move after a win or loss | 409 | `GAME_COMPLETE` | unchanged |
| Save fails (`X-Training-Failure: after-write`) | 500 | `SAVE_FAILED` | last confirmed state kept |

Every error body: `{ "code", "message", "requestId" }`. The `requestId` matches the telemetry record.

Accepted moves:

- Moving into an open door (key held): one move charged. The door stays open for the rest of the game.
- Entering a ghost cell for the **first time in the game**: one move, plus the ghost's penalty (2 moves, −5 score). The ghost's id is added to `ghostsEncountered`.
- Entering a ghost cell **again** (already in `ghostsEncountered`): one move only, no penalty.
- Entering a clue: +10 score, id added to `collected`. Entering the key: +5 score, `hasKey` = true, `"key"` added to `collected`. Each pickup happens once.
- Movement that exhausts the budget without a win: `status` = `lost`.
- Reaching the exit with all three clues **and** `hasKey` = true: `status` = `won`. Final score adds 1 point per remaining move.
- A move that would exhaust the budget on the same step as a win: the win is checked first (as in the reference rules).

Ghost penalties never set `status` to `lost` on their own. Only the move budget can end the game by losing.

## 5. Hint (Detective's Journal): `POST /api/sessions/{id}/hint`

Request body: ignored (kept for compatibility). The server loads the stored session.

Response 200: `{ "hint": { "action": { "type": "move", "direction": "east" }, "explanation": "…" } | null, "source": "model" | "fallback", "requestId": "…" }`.

Failure: 503 `HINT_UNAVAILABLE` when the hint service is down or returns an invalid envelope. Stored state unchanged. The page shows a clear message (existing behaviour).

Validation rules kept from `main`: the suggested direction must be legal from the stored state; explanation 1–160 characters; `source` is `model` or `fallback`.

Hint never moves the player and never changes stored state.

## 6. Other endpoints

- `GET /api/sessions/{id}`: 200 envelope (with the session's `board`) or 404 `NOT_FOUND`.
- `GET /health` (and `/healthz`): 200 `Healthy`, or 503 without schema. Unchanged.

## 7. Rules summary (for the contract reader)

Win requires **all** of: status `playing`, position is the exit, `clue-1`, `clue-2`, `clue-3` and `key` collected, `hasKey`. The key rule is enforced by the rules engine, not only by the map.

Score = 10 × clues + 5 × key − 5 × ghosts encountered (once per ghost) + remaining moves on a win.

Winning route on the classic board (20 steps, 22 moves used, score 34) is recorded in `docs/PLANNING.md`. Generated boards have their own routes; the solver finds the cheapest one (`Rules/MansionBoardGenerator.cs`).

## 8. Approved decisions (recorded)

| # | Decision | Effect on this contract |
|---|---|---|
| A | Wall at (4,1), approved | Exit is reachable only through the door (see the board in §2) |
| B | The key must be collected before the locked door. Entering the door without the key is rejected with `DOOR_LOCKED` and **no move is consumed** | §4 table |
| C | C# is the single source of truth for permitted moves and rules | The hint service no longer keeps `treasure-rules.mjs` for this board. It requests the permitted directions from the C# server. §5 describes the request |
| D | Ghost locations are visible from the start | The board in §2 lists ghosts; the page draws them before any encounter. Penalty values appear in the on-screen legend (see note below) |

Note for D: "locations visible" is the approved requirement. The penalty values are also shown in the legend as plain information. If you want the penalty hidden until the first encounter, tell me and I'll change the legend text.

Interpretation for C (please confirm): the phrase "the hint service must request permitted moves from the server" is implemented as the C# server computing the permitted directions for the stored state and sending them with the hint request. The hint service may only choose from that list and must reject anything else. It does not compute movement rules.

Compatibility (superseded): the reference sessions of the earlier release are no longer read. They are refused, not reinterpreted (see "Retired boards").

## Retired boards (this release)

A stored session whose `boardId` is not `mansion-5x5` (for example a row written by the retired 3x3 treasure board)
is never read as another game and never changed. Every route that loads it returns:

```
HTTP 410
{ "code": "BOARD_RETIRED",
  "message": "This session belongs to a board that is no longer played. It was not changed.",
  "requestId": "req-..." }
```

Covered by `checks/mansion_retired_row_check.py` (GET, action and hint on the row return 410; the row's raw bytes are unchanged;
`GET /api/boards/reference` and `POST /api/sessions` with `reference` return 404; a Mansion session still works on the same database).
