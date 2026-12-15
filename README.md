# Haunted Mansion Mystery (5×5): technical README

Written for: developers, reviewers and the next learner who builds, runs or maintains this project.

- Main P5 navigation (start here): [../README.md](../README.md)
- Final status and limits: [docs/FINAL-ACCEPTANCE-REPORT.md](docs/FINAL-ACCEPTANCE-REPORT.md)
- Evidence index (every test, with exit codes and log paths): [evidence/EVIDENCE-INDEX.md](evidence/EVIDENCE-INDEX.md)
- Screenshots: [evidence/mansion-only/screenshots/current-20261214/](evidence/mansion-only/screenshots/current-20261214/) (index: [SCREENSHOT-INDEX.md](evidence/mansion-only/SCREENSHOT-INDEX.md))

This repository holds one game: **Haunted Mansion Mystery**, a 5×5 board. The earlier 3×3 Treasure Hunt has been removed from the code. Its evidence is kept separately and labelled legacy.

## What the game is

A detective starts at (0,4) on a 5×5 board. Collect three clues (10 points each) and the key (5 points), open the door, and reach the exit. Two ghosts cost 2 moves and 5 points each, once per ghost. The game starts with 26 moves; winning adds one point per move left. Rules are in `Rules/` and are the single source of truth.

**Every New game is a new arrangement.** The clues, key, ghosts, locked door, exit and walls are placed at random. A board is kept only if the rules engine can solve it inside the move budget (the cheapest route costs 14–22 moves, ghost penalties included). A new game never repeats the layout of the game it replaces. The board is saved with its session, so a reloaded game keeps its arrangement. The approved fixed board is still available as `layout: "classic"` (used by the scripted tests). See [docs/API-CONTRACT-MANSION.md](docs/API-CONTRACT-MANSION.md) §3.

## Architecture

```
Browser page (Api/wwwroot/mansion.html, mansion.js)
      │  HTTP/JSON: /api/sessions, /actions, /hint
      ▼
ASP.NET Core 10 minimal API (Api/)  ──►  SQLite (table Sessions; file set by GAME_DB)
      │  calls the rules engine (Rules/) for every move, every board and every solve
      │  sends only the legal directions to the hint service
      ▼
Hint service (hint-server/, Node)  — chooses one of the directions the API sent; holds no board or rules
```

- **Rules (`Rules/`):** C# is the single source of truth for movement, costs, ghosts, keys, the door, the exit and the score. The board generator (`MansionBoardGenerator.cs`) uses the same rules to solve each candidate board.
- **API (`Api/`):** routes in `Routes.cs`; sessions in `GameDb.cs` (JSON `{board, state}` per row; older rows hold the bare state and are read as the classic board); board and hint plumbing in `Boards.cs` and `HintClient.cs`.
- **Page (`Api/wwwroot/`):** draws each session's own board from the API response. The page does not compute rules.
- **Hint service (`hint-server/server.mjs`):** `success` mode is a deterministic simulation, not a live model. It never changes game state. A reply that breaks the contract becomes HTTP 503 `HINT_UNAVAILABLE`.
- **Storage:** one table, `Sessions(SessionId, BoardId, StateJson)`. Migration `20261010222958_InitialSessions` is the only migration.

## Layout

| Path | What it is |
|---|---|
| `Rules/` | Mansion rules, board, board generator, board document (`Academy.Rules.Mansion`) |
| `Rules.Mansion.Tests/` | 34 tests: rules U1–U25 and generator G1–G9 |
| `Api/` | ASP.NET Core minimal API, EF Core 10 with SQLite, static page in `Api/wwwroot/` |
| `Tests.Mansion/` | HTTP tests H1–H24 and J7 against a running API |
| `hint-server/` | Node hint service and its contract tests (`npm test`) |
| `checks/` | Python checks (rehearsal, legacy row, retired row, restart, schema, hint failure, hint contract, telemetry) |
| `checks/browser/` | Playwright (Chromium) browser suite and screenshot scripts; `package.json` pins Playwright 1.61.0 |
| `release/p5_release.py` | P5-owned release wrapper around the supplied `release.py` (read-only, not in this repository) |
| `docs/` | Final acceptance report, API contract, test plan, checklist, planning (historical), acceptance report (superseded) |
| `evidence/` | Results: `mansion-only/` (current), (legacy 3×3 record, removed 2026-12-14) (legacy, excluded), `pre-migration-mansion/` (historical) |
| `Academy.slnx` | Solution file: the four .NET projects above |
| `Containerfile` | Container recipe for the API (publish output is copied to `/app`) |

## Prerequisites

Versions used for the 2026-12-14 verification run:

- .NET SDK 10.0 (10.0.404)
- Node.js 22 (22.22.1), for the hint service and browser checks
- Python 3 (3.14.4), for the check scripts
- Playwright 1.61.0 in `checks/browser/` (run `npm install` there). Browser binaries are needed for Playwright; the browser checks were run in headless Chromium
- Podman 5.7.0 only for the release wrapper

## Build

From this folder (`source/`):

```
dotnet build Academy.slnx -c Release
```

The build output goes to `bin/` and `obj/`, which Git ignores. The 2026-12-14 build reported 0 warnings and 0 errors for each project.

## Start the API

The API must be started from the `Api/` folder, because its content root is that folder. Starting it elsewhere gives a 404 page and a `WebRootPath was not found` warning in the log.

```
cd Api
dotnet bin/Release/net10.0/Api.dll --migrate                 # once, for a new database
STORE=sqlite GAME_DB=/path/to/game.db \
  HINT_URL=http://127.0.0.1:5056 \
  TRAINING_FAILURES=1 \
  dotnet bin/Release/net10.0/Api.dll --urls http://127.0.0.1:5970
```

Use a new file for `GAME_DB` in tests. `TRAINING_FAILURES=1` enables the injected save failure used by test H14; leave it out for a normal run. `HINT_URL` defaults to `http://127.0.0.1:5056` if you omit it.

The `--migrate` step runs once to create the schema, and the API then starts. The API built with `dotnet build` is in `Api/bin/Release/net10.0/`.

## Start the hint service

```
cd hint-server
HINT_MODE=success node server.mjs
```

It listens on `127.0.0.1` at port `HINT_PORT` (default `5056`). `HINT_MODE` is `success` (simulated model), `validation` or `timeout` (both give the fallback). Check it with `curl http://127.0.0.1:5056/healthz`; it returns `Healthy`.

## Open the game

Open the API's root URL in a browser, for example `http://127.0.0.1:5970/`. Press **New game** for a new arrangement. The session ID appears in the **Session** box; paste one into **Load** to resume it. A refresh restores the last session.

## Run the tests

Run these from `source/`:

```
dotnet test Rules.Mansion.Tests/Rules.Mansion.Tests.csproj -c Release   # rules and generator (34 tests)
(cd hint-server && npm test)                                          # hint contract (25 tests)
```

HTTP suite (needs a running API started as above, with `TRAINING_FAILURES=1`):

```
BASE_URL=http://127.0.0.1:5970 TRAINING_FAILURES=1 dotnet run --project Tests.Mansion -c Release
```

Browser suite (needs a running API and hint service):

```
(cd checks/browser && node mansion.mjs http://127.0.0.1:5970 success)
```

Rehearsal (starts its own API and hint service in a new workspace; choose `success`, `validation` or `timeout`):

```
python3 checks/mansion_rehearse.py --hint-mode success --workspace <new dir>
```

Other checks, each in a new workspace: `checks/mansion_legacy_row_check.py`, `checks/mansion_retired_row_check.py`, `checks/mansion_hint_failure_check.py`, `checks/mansion_restart_check.py --port <free port>`, `checks/mansion_schema_check.py`, `checks/mansion_telemetry.py`. Their exact commands are in [evidence/EVIDENCE-INDEX.md](evidence/EVIDENCE-INDEX.md).

Screenshot package: `node checks/browser/mansion-evidence-capture.mjs <baseUrl> <outDir>`.

## Development notes

- Keep test databases and scratch output outside this repository. `*.db`, `bin/`, `obj/`, `publish/` and `node_modules/` are ignored by `.gitignore`. Use a new `GAME_DB` file for every test run.
- Do not change the rules in `Rules/` to make a test pass. The rules tests and the generator's solver both use them.
- The hint service must not contain board or rule logic. It chooses among the directions the API sends.
- Evidence is written under `evidence/`. Superseded runs are in `evidence/mansion-only/historical/`; do not rewrite them. Add new runs in a new folder and link them from `evidence/EVIDENCE-INDEX.md`.

## Hint service: how it fits

The API computes the legal directions and the target. The hint service only picks one of those directions. Invalid or contract-breaking replies become a 503 `HINT_UNAVAILABLE`; the game state never changes because of a hint failure. Modes: `success` (model), `validation` and `timeout` (fallback).

## Release (local Podman)

The release wrapper runs the Mansion checks, builds the image and reconciles a local pod. It does not change the supplied `release.py` or `run.py`.

Subcommands: `init`, `pipeline`, `select`, `sync`, `check`, `stop`. Run `python3 release/p5_release.py --help` for the arguments. The commands used in earlier runs are in [evidence/mansion-only/release-workflow/](evidence/mansion-only/release-workflow/) (historical; not re-run in 2026-12-14).

Only local Podman was tested. The classroom Argo CD path, Git remote and Service were not run.

## Retired boards

A session stored under the old `reference` board returns 410 `BOARD_RETIRED`. It is not read as Mansion and is not changed. This is documented in [docs/API-CONTRACT-MANSION.md](docs/API-CONTRACT-MANSION.md).

## Known limits

- Container-level telemetry and the R7 rollback drill are not verified (see the final report).
- Browser tests are headless Chromium only.
- Hint `success` mode is simulated. It is not a live model.
- The brief requires a facilitator-prepared adapter for an alternative game. **Mansion has not been approved by the facilitator.**
- Git history still contains the 3×3 code. It was not rewritten.
