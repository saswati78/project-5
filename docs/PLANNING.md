# Haunted Mansion Mystery: Phase 2 design draft (for approval, no code yet)

Written for: the project owner. Status: **historical design draft (superseded).** The design was implemented; the current state is in [FINAL-ACCEPTANCE-REPORT.md](FINAL-ACCEPTANCE-REPORT.md). The text below is kept as the design record and its "DRAFT" wording is not current.

> **Historical document.** Written when the 3x3 treasure board was still part of this release. The 3x3 board was removed
> in the Mansion-only release. See `README.md` and `docs/ACCEPTANCE-REPORT.md` for the current state.

## Decisions so far

| # | Question | Answer |
|---|---|---|
| 1 | P5 conflict: branch `haunted-mansion` off `main`, or facilitator adapter? | **Open** |
| 2 | Move permitted-move logic into C# (hint server stops duplicating rules)? | **Approved.** C# is the single source of truth for permitted moves and rules |
| 3 | Sprites: pixel-art images or drawn by me? | **Drawn with CSS and SVG** (no image files) |

## Map (5×5, x = column 0–4 left to right, y = row 0–4 top to bottom)

```
        x=0      x=1      x=2      x=3      x=4
y=0   floor    CLUE 1   WALL     DOOR     EXIT
y=1   floor    WALL     WALL     floor    WALL
y=2   CLUE 2   floor    WALL     floor    GHOST B
y=3   WALL     floor    GHOST A  CLUE 3   floor
y=4   START    floor    KEY      WALL     floor
```

| Object | Cell | Notes |
|---|---|---|
| Detective (start) | (0,4) | |
| Clues (3) | (1,0), (0,2), (3,3) | Each worth 10 points |
| Mansion key | (2,4) | Worth 5 points |
| Walls | (1,1), (2,0), (2,1), (2,2), (0,3), (3,4), (4,1) | Block movement. (4,1) added so the exit is only reachable through the door |
| Locked door | (3,0) | Needs the key |
| Ghost A | (2,3) | On the only link between the west and east sides |
| Ghost B | (4,2) | Optional hazard, not on any required route |
| Exit | (4,0) | Only reachable through the door |

Every required object is reachable. The map is fully visible: nothing is hidden.

## Winning route (checked by hand)

Start (0,4). Each step costs 1 move. Ghost A adds a 2-move penalty when entered.

| Step | Move | To | Event |
|---|---|---|---|
| 1 | E | (1,4) | |
| 2 | E | (2,4) | Key collected |
| 3 | W | (1,4) | |
| 4 | N | (1,3) | |
| 5 | N | (1,2) | |
| 6 | W | (0,2) | Clue 2 |
| 7 | N | (0,1) | |
| 8 | N | (0,0) | |
| 9 | E | (1,0) | Clue 1 |
| 10 | W | (0,0) | |
| 11 | S | (0,1) | |
| 12 | S | (0,2) | |
| 13 | E | (1,2) | |
| 14 | S | (1,3) | |
| 15 | E | (2,3) | Ghost A: +2 move penalty, -5 score |
| 16 | E | (3,3) | Clue 3 |
| 17 | N | (3,2) | |
| 18 | N | (3,1) | |
| 19 | N | (3,0) | Door opens (key held) |
| 20 | E | (4,0) | Exit, all clues held: **win** |

Moves used: 20 steps + 2 ghost penalty = **22**.

## Values

| Item | Proposed value | Why |
|---|---|---|
| Move budget | **26** | The winning route needs 22, which leaves 4 spare moves for mistakes. |
| Clue | 10 points each, 3 clues (30) | Clear, matches the reference game's scale. |
| Key | 5 points | Rewards finding the key. |
| Ghost encounter | +2 extra moves, -5 score. **Not** instant loss | Ghosts are dangerous but do not make the board unwinnable. |
| Win bonus | 1 point per move left | Rewards efficiency. |
| Score at the winning route | 30 + 5 - 5 + 4 = **34** | Check value for tests. |

## Rules

- **Movement:** four directions, one cell at a time. Leaving the board, or entering a wall, is rejected with no change and no move charged.
- **Door:** moving into the locked door without the key is rejected with no change and no move charged. With the key, the door opens for the rest of the game and a move is charged.
- **Exit:** reaching the exit before all three clues are held is rejected with no change (`EXIT_LOCKED`). With all three clues, it is a win.
- **Ghost:** entering a ghost cell costs 1 move plus the 2-move penalty, and -5 score. The ghost stays where it is (no movement AI), so tests are deterministic.
- **Loss:** the game is lost (CASE FAILED: out of moves) when moves reach 0 without a win.
- **Completion:** after a win or loss, every action is rejected with 409 `GAME_COMPLETE` and the stored state does not change (existing G1 behaviour).

## API contract changes (summary for Phase 3)

- New board id `mansion-5x5`. `reference` stays unchanged.
- State adds: `hasKey`, `doorOpen`, `cluesCollected` (or reuses `collected` for clue and key ids), `ghostEncounters`.
- New error codes: `DOOR_LOCKED`, `EXIT_LOCKED`.
- Hint: the server sends the permitted directions; the hint server no longer computes them (decision 2).
- Compatibility: old sessions (`reference`) keep working. New fields get defaults when read, so no new EF migration is expected. Phase 3 will confirm this with a test.

## Detective's Journal (hint)

Points to the next required objective (key, then clues, then the door, then the exit) along a shortest route, avoiding ghosts where possible. Returns a permitted direction and a short explanation. Never moves the player.

## Sprites (decision 3)

Drawn as inline SVG pixel blocks in the page (no image files): detective, clue, key, ghost, locked door, open door, exit, wall and floor tiles. Each has a text label for screen readers.

## What I need from you

1. Approve (or change) the map, budget, and values above.
2. Decide question 1 (branch `haunted-mansion` or facilitator adapter).
3. Decide question 2 (move permitted-move logic into C#).

Once approved, Phase 3 documents the full API contract and test plan, and waits for approval again before any backend code.

## Design check (Phase 2 verification)

A design-only script (not game code) checked this map: every required object is reachable from the start, no
walls are entered on the proposed route, the door opens only with the key, the exit is reached only with all
three clues, and (on the classic board, the one fixed layout this document describes) the 20-step route ends in a win with 4 moves left and a score of 34. Generated boards are checked by the solver in `Rules/MansionBoardGenerator.cs`. The script is not part
of the game and is not committed.

## Branch

Branch `haunted-mansion` was created from `main` at `eb484cc`. The `main` branch is not changed by this work.
