# API contract: Haunted Mansion Mystery (Phase 3 draft, branch `haunted-mansion`)

Written for: the project owner and the reviewer, before any backend code. **Status: DRAFT, awaiting approval.**
The `reference` (treasure hunt) contract on `main` is unchanged and remains the P5 submission.

## 1. Summary of changes

| Area | Existing (`main`) | New (`haunted-mansion`) | Compatible? |
|---|---|---|---|
| Board ids | `reference` only | `reference` (unchanged) and `mansion-5x5` | Yes |
| Paths | `/api/boards/{id}`, `/api/sessions`, `/api/sessions/{id}`, `/actions`, `/hint`, `/health` | Same paths | Yes |
| Session envelope | `sessionId`, `boardId`, `state`, `id` | Same. `state` gains fields | Yes (additive) |
| `GameState` | position, movesRemaining, score, collected, status | adds `hasKey`, `doorOpen`, `ghostsEncountered` | Yes (additive, defaults on read) |
| Action errors | 400, 404, 409 `ILLEGAL_ACTION` / `GAME_COMPLETE`, 500 `SAVE_FAILED` | adds 409 `DOOR_LOCKED`, 409 `EXIT_LOCKED` | Yes (new codes only) |
| Hint | forwards board and state; hint server computes permitted moves | server computes permitted directions and sends them (decision 2, see §8) | Response shape unchanged |
| Storage | `Sessions(SessionId, BoardId, StateJson)` | same table; `StateJson` holds the new fields | No schema change |

No breaking change is planned. Every existing `reference` response keeps its current fields and values.

## 2. Board resource: `GET /api/boards/mansion-5x5`

Returns 200 with the board (used by the page to draw the grid). Fields:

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

Note: `{"x":4,"y":1}` is the proposed wall fix (pending approval, see §8). Without it the exit can be reached without the key.

Unknown board: 404 `NOT_FOUND`, with `requestId`.

## 3. Session start: `POST /api/sessions`

Request: `{ "boardId": "mansion-5x5" }` (or `"reference"`). Other values: 404 `NOT_FOUND`. Missing or non-string `boardId`: 400 `INVALID_REQUEST`.

Response 201 with `Location` and the envelope:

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
  "id": "9f1c…"
}
```

`collected` holds ids of clues and the key (for example `"clue-1"`, `"key"`). For `reference` sessions, the new fields are also present with their default values, so one shape serves both boards.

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

- `GET /api/sessions/{id}`: 200 envelope or 404 `NOT_FOUND`. Unchanged.
- `GET /health` (and `/healthz`): 200 `Healthy`, or 503 without schema. Unchanged.

## 7. Rules summary (for the contract reader)

Win requires **all** of: status `playing`, position is the exit, `clue-1`, `clue-2`, `clue-3` and `key` collected, `hasKey`. The key rule is enforced by the rules engine, not only by the map.

Score = 10 × clues + 5 × key − 5 × ghosts encountered (once per ghost) + remaining moves on a win.

Winning route (20 steps, 22 moves used, score 34) is recorded in `docs/PLANNING.md`.

## 8. Open items that affect this contract

1. **Map fix (needs your approval):** add a wall at (4,1). Without it, the exit can be reached without the key (checked by script). The rules-level key check is added regardless.
2. **Decision 2 (still open):** this draft assumes the server computes permitted directions and sends them to the hint service, so the duplicate rules in `hint-server/treasure-rules.mjs` are removed for this board.
3. **Compatibility test:** `reference` sessions created before this change must still load with the new fields defaulted. Covered in the test plan.
