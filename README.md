# Haunted Mansion Mystery (5×5)

Written for: the facilitator, reviewers, and the next learner who runs this project.

This repository holds one game: **Haunted Mansion Mystery**, a 5×5 board. The earlier 3×3 Treasure Hunt has been removed from the code. Its evidence is kept separately and labelled legacy.

Status and limits are in [docs/ACCEPTANCE-REPORT.md](docs/ACCEPTANCE-REPORT.md). Blank human items are in [docs/SUBMISSION-CHECKLIST.md](docs/SUBMISSION-CHECKLIST.md).

## What the game is

A detective starts at (0,4) on a 5×5 board. Collect three clues (10 points each) and the key (5 points), open the door, and reach the exit. Two ghosts cost 2 moves and 5 points each, once per ghost. The game starts with 26 moves; winning adds one point per move left. Rules are in `Rules/` and are the single source of truth.

## Layout

| Path | What it is |
|---|---|
| `Rules/` | Mansion rules, board, models (`Academy.Rules.Mansion`) |
| `Rules.Mansion.Tests/` | 25 rules tests (U1–U25) |
| `Api/` | ASP.NET Core minimal API, EF Core 10 with SQLite, static page in `Api/wwwroot/` |
| `Tests.Mansion/` | HTTP tests (H1–H16, J7) against a running API |
| `hint-server/` | Node hint service (simulated model; no keys) and its contract tests |
| `checks/` | Python checks (rehearsal, restart, schema, hint failure, hint contract, telemetry, retired row) and `checks/browser/` (Playwright) |
| `release/p5_release.py` | P5-owned release wrapper around the supplied `release.py` (read-only) |
| `docs/` | API contract, test plan, acceptance report, checklist, planning (historical) |
| `evidence/` | Results: `mansion-only/` (current), `pre-migration-mansion/` (historical), `archive-treasure-hunt-3x3/` (legacy, excluded) |

## Build and test

```
dotnet build Academy.slnx -c Release
dotnet test Rules.Mansion.Tests/Rules.Mansion.Tests.csproj -c Release
cd hint-server && npm test
```

Run the HTTP and browser suites through the rehearsal, which starts the API and hint service:

```
python3 checks/mansion_rehearse.py --hint-mode success      # or validation, timeout
```

Browser tests need Playwright and Chromium in `checks/browser/` (`npm install` there; `node_modules` is not committed).

## Hint service

The API computes the legal directions and the target. The hint service only picks one of those directions. Invalid or contract-breaking replies become a 503 `HINT_UNAVAILABLE`; the game state never changes because of a hint failure. Modes: `success` (model), `validation` and `timeout` (fallback).

## Release (local Podman)

The release wrapper runs the Mansion checks, builds the image and reconciles a local pod. It does not change the supplied `release.py` or `run.py`.

Subcommands: `init`, `pipeline`, `select`, `sync`, `check`, `stop`. Run `python3 release/p5_release.py --help` for the arguments; the exact commands used are in [evidence/mansion-only/release-workflow/](evidence/mansion-only/release-workflow/).

Only local Podman was tested. The classroom Argo CD path, Git remote and Service were not run.

## Retired boards

A session stored under the old `reference` board returns 410 `BOARD_RETIRED`. It is not read as Mansion and is not changed. This is documented in [docs/API-CONTRACT-MANSION.md](docs/API-CONTRACT-MANSION.md).

## Known limits

- Container-level telemetry and the R7 rollback drill are not verified (see acceptance report).
- Browser tests are headless Chromium only.
- The brief requires a facilitator-prepared adapter for an alternative game. **Mansion has not been approved by the facilitator.**
- Git history still contains the 3×3 code. It was not rewritten.
