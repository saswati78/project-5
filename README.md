
# Haunted Mansion Mystery (P5)

A browser-based 5×5 grid adventure game where a detective explores a haunted mansion, collects three clues and the mansion key, avoids ghosts, unlocks the door and reaches the exit before running out of moves.

The rules, game state and validation run on the server using a C# rules engine and ASP.NET Core 10 API. SQLite stores game sessions. The browser sends player actions and displays the state confirmed by the server. A separate Node.js hint service recommends moves using only the legal actions supplied by the API.

Every new game generates a randomized mansion layout. A solver checks that the generated board is solvable within the available move budget. A fixed Classic layout is also available for compatibility and automated testing.

## Requirements

| **Tool** | **Version** | **Check** |
|---|---|---|
| .NET SDK | 10.0.x | `dotnet --version` |
| Node.js | 22.x | `node --version` |
| Python | 3.x | `python3 --version` |
| Playwright | 1.61.0 | Installed in `checks/browser/` |
| Chromium | Headless | Required for browser checks |
| Podman | 5.7.0 | Required for the release wrapper |

## Game rules

| **Element / action** | **Effect** |
|---|---|
| Starting position | (0,4) |
| Initial move budget | 26 moves |
| Collect a clue | +10 points |
| Collect the key | +5 points |
| Encounter a ghost | -5 points and 2 additional moves |
| Remaining moves at victory | +1 point per move |
| Locked door | Requires the mansion key |
| Exit | Reach after collecting all three clues and the key |

Each ghost penalty applies only once. Revisiting an already encountered ghost does not apply the penalty again.

Invalid moves, including moves into walls, outside the board or through a locked path, are rejected without consuming a move.

## Run the game

Run the commands from the `source` folder.

### 1. Build the project

```bash
dotnet build Academy.slnx -c Release
```

### 2. Start the hint service

Open a separate terminal:

```bash
cd hint-server
HINT_MODE=success node server.mjs
```

The hint service listens on port `5056` by default.

### 3. Start the API

Open another terminal:

```bash
cd Api
```

Run the database migration:

```bash
STORE=sqlite \
GAME_DB=/tmp/haunted-mansion.db \
dotnet bin/Release/net10.0/Api.dll --migrate
```

Start the API:

```bash
STORE=sqlite \
GAME_DB=/tmp/haunted-mansion.db \
HINT_URL=http://127.0.0.1:5056 \
dotnet bin/Release/net10.0/Api.dll --urls http://127.0.0.1:5970
```

Keep both terminals running.

### 4. Open the game in a browser

Open:

[http://127.0.0.1:5970/](http://127.0.0.1:5970/)

Press `Ctrl+C` in the API and hint-service terminals to stop them.

The SQLite database stores game sessions. Use a different absolute `GAME_DB` path for a fresh database. Use the same database path for migration and normal API startup.

## Play

- **New game** starts a new session with a randomized, solvable board.
- Use the four direction buttons to move the detective.
- Collect all three clues and the mansion key.
- Avoid ghosts because encounters reduce points and consume additional moves.
- Unlock the door and reach the exit to win.
- **Get a hint** requests one permitted move. A hint never moves the detective.
- **Load** restores an existing game session using its ID.
- Refreshing the browser restores the current session and its board.
- Invalid actions are rejected by the server.
- The game ends when the detective wins or runs out of moves.

## Project architecture

The application uses a server-authoritative architecture. The browser handles presentation and user interaction, while the backend validates every game action.

```text
                    PLAYER
                       |
                       v
              BROWSER GAME PAGE
                HTML / CSS / JS
                       |
                       | HTTP / JSON
                       v
              ASP.NET CORE 10 API
                       |
             +---------+---------+
             |                   |
             v                   v
       C# RULES ENGINE        SQLITE
             |
             | Supplies legal moves
             v
        NODE.JS HINT SERVICE
             |
             | Returns a permitted hint
             v
        ASP.NET CORE API
             |
             v
       BROWSER DISPLAYS
        UPDATED GAME STATE
```

### Main components

| **Component** | **Responsibility** |
|---|---|
| Browser interface | Displays the board, controls and game status |
| ASP.NET Core API | Handles requests, sessions and game actions |
| C# rules engine | Validates moves, scoring, ghosts, keys and winning conditions |
| Board generator | Creates randomized boards and checks solvability |
| SQLite | Stores game sessions and their board arrangements |
| Node.js hint service | Selects a hint from the legal moves supplied by the API |

The C# rules engine is the single source of truth. The hint service does not maintain its own game state or independently decide which moves are legal.

## Run the tests

Run commands from the `source` folder.

| **What** | **Command / test location** | **Recorded result** |
|---|---|---|
| Build | `dotnet build Academy.slnx -c Release` | 0 warnings, 0 errors |
| Rules and generator tests | `Rules.Mansion.Tests/` | 34 passed |
| HTTP/API tests | `Tests.Mansion/` | 25 passed |
| Hint contract tests | `hint-server/` | 25 passed |
| Browser tests | `checks/browser/` | 20 passed |
| Rehearsal checks | `checks/` | See recorded evidence |

See the [Evidence Index](source/evidence/EVIDENCE-INDEX.md) for recorded commands, logs, exit codes and test results.

For exact test setup and execution instructions, see [source/README.md](source/README.md).

## Randomized board generation

- Every new game creates a randomized 5×5 layout.
- The positions of clues, the key, ghosts, walls, door and exit can change.
- The C# solver checks whether a generated board can be completed within the move budget.
- Unsolvable candidates are rejected.
- A new game does not reuse the immediately previous layout.
- The generated board is stored with its session.
- Refreshing or loading a session restores its original board.
- A fixed Classic layout remains available for compatibility and automated tests.

## Project layout

```text
source/
│
├── Api/
│   ├── wwwroot/
│   │   └── Browser game interface
│   ├── Routes.cs
│   ├── Program.cs
│   ├── GameDb.cs
│   ├── HintClient.cs
│   ├── SqliteStore.cs
│   └── Api.csproj
│
├── checks/
│   ├── browser/
│   ├── mansion_hint_contract_check.py
│   ├── mansion_hint_failure_check.py
│   ├── mansion_rehearse.py
│   ├── mansion_restart_check.py
│   ├── mansion_rollback_check.py
│   ├── mansion_schema_check.py
│   └── mansion_telemetry.py
│
├── docs/
│   ├── ACCEPTANCE-REPORT.md
│   ├── API-CONTRACT-MANSION.md
│   ├── FINAL-ACCEPTANCE-REPORT.md
│   ├── PLANNING.md
│   ├── SUBMISSION-CHECKLIST.md
│   └── TEST-PLAN-MANSION.md
│
├── evidence/
│   ├── mansion-only/
│   └── pre-migration-mansion/
│
├── hint-server/
│   ├── server.mjs
│   ├── package.json
│   ├── Containerfile
│   └── test/
│
├── release/
│   └── p5_release.py
│
├── Rules/
│   ├── Mansion5x5.cs
│   ├── MansionBoardDocument.cs
│   ├── MansionBoardGenerator.cs
│   ├── MansionModels.cs
│   └── MansionRules.cs
│
├── Rules.Mansion.Tests/
│   ├── MansionGeneratorTests.cs
│   └── MansionRulesTests.cs
│
├── Tests.Mansion/
│   ├── FixtureSupport.cs
│   └── Program.cs
│
├── .gitignore
├── Academy.slnx
├── Containerfile
├── global.json
└── README.md
```

## Important project files

| **Path** | **Purpose** |
|---|---|
| `Api/` | ASP.NET Core API, session management and storage |
| `Api/wwwroot/` | Browser game interface |
| `Rules/` | C# rules, board models and randomized board generator |
| `Rules.Mansion.Tests/` | Unit tests for rules and board generation |
| `Tests.Mansion/` | HTTP/API integration tests |
| `hint-server/` | Node.js hint service and contract tests |
| `checks/` | Python verification and rehearsal scripts |
| `checks/browser/` | Playwright browser tests |
| `docs/` | Technical documentation and project reports |
| `evidence/` | Test logs, verification records and screenshots |
| `release/` | P5 release workflow wrapper |
| `Academy.slnx` | .NET solution file |
| `Containerfile` | Container build instructions |

## Evidence and documentation

- [Technical README](source/README.md) — detailed setup, architecture and development instructions.
- [API Contract](source/docs/API-CONTRACT-MANSION.md) — API endpoints and behaviour.
- [Test Plan](source/docs/TEST-PLAN-MANSION.md) — testing strategy and coverage.
- [Final Acceptance Report](source/docs/FINAL-ACCEPTANCE-REPORT.md) — project status and limitations.
- [Submission Checklist](source/docs/SUBMISSION-CHECKLIST.md) — remaining course requirements.
- [Evidence Index](source/evidence/EVIDENCE-INDEX.md) — recorded test evidence.
- [Screenshot Index](source/evidence/mansion-only/SCREENSHOT-INDEX.md) — game screenshots.
- [Reflection](reflection.md) — project reflection.
- [Learner Manual](P5-Learner-Manual.docx) — course documentation.

## Limits

- The hint service uses a simulated model in `success` mode. It is not a live AI model.
- Facilitator approval for Haunted Mansion as an alternative game is pending.
- Human course requirements, including peer review, individual demonstrations and hint judgements, require separate completion.
- Certain release and classroom-platform activities, including the full R7 rollback drill, container-level telemetry, Argo CD and classroom deployment, have not been completed.

See the [Final Acceptance Report](source/docs/FINAL-ACCEPTANCE-REPORT.md) for the exact status of completed and pending requirements.

---

**Project:** Haunted Mansion Mystery  
**Course:** Project 5 (P5)  
**Board:** 5×5  
**Backend:** ASP.NET Core 10 / C#  
**Database:** SQLite  
**Hint service:** Node.js
