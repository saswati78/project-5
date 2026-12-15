# Mansion-only evidence (active)

Written for: the instructor. This is the evidence for Haunted Mansion Mystery (5×5). Legacy 3×3 results are in (legacy 3×3 record, removed 2026-12-14) and are not used here.

Status summary and every requirement: [../../docs/FINAL-ACCEPTANCE-REPORT.md](../../docs/FINAL-ACCEPTANCE-REPORT.md). Index of every file: [../EVIDENCE-INDEX.md](../EVIDENCE-INDEX.md).

The newest results are in `final-verification-20261214/` (status file: `status.txt`) and `screenshots/current-20261214/` (24 PNG, manifest, run log). They run the generated-board code on the uncommitted working tree on top of `9ff5455`. Everything else in this folder is older and says so in the table.

## Folders

| Folder | Contents | Run date (local) | Status |
|---|---|---|---|
| `final-verification-20261214/` | **Current.** Build (4 projects), rules (34), hint service (25), HTTP (25), independent API verifier (184 checks, 25 boards), real-click browser verifier (43), browser suite (20), rehearsal in three modes, legacy-row (9), retired-row (11), J4/J5 (39), J6 (13), P4 (11), R6 (16), R5 from source. `status.txt` has timestamps and exit codes. `result-files/` holds rehearsal JSON and the verifier scripts | 2026-12-14 | PASS (all exit 0); R7, container telemetry NOT RUN |
| `screenshots/current-20261214/` | **Current.** 24 PNG in `generated-board/`, `gameplay/`, `scoring/`, `hint-service/`, `game-completion/`, `api/`, `persistence/`, `not-captured/`; `screenshot-manifest.json` (expected and actual values); `capture-run.log` (50 checks, all PASS) | 2026-12-14 | PASS (values checked by script; 4 images checked by eye) |
| `historical/review-20261212/` | Previous pass on the generated-board code: build, rules (34), hint service (25), HTTP H1–H24 + J7 (25), browser B1–B17 (20), three rehearsal modes, J4/J5, J6, P4, R6, R5, legacy-row, retired-row. Logs and result JSON, no databases | 2026-12-12 | PASS (superseded by the 2026-12-14 pass) |
| `historical/screenshots/generated-board/` | 8 PNG of generated boards (G01–G08) and `screenshot-manifest.json` | 2026-12-12 | PASS (superseded by `current-20261214/`) |
| `historical/screenshots/classic-compat/` | 13 PNG of the classic (fixed) board and `screenshot-manifest.json` | 2026-12-12 | PASS (earlier; kept) |
| `historical/screenshots/top-level-2026-12-11/` | 13 PNG and manifest of the classic board, captured before the feature | 2026-12-11 23:52 | HISTORICAL (superseded by `classic-compat/`) |
| [SCREENSHOT-INDEX.md](SCREENSHOT-INDEX.md) | What each screenshot shows, how it was captured, and the screens NOT CAPTURED | 2026-12-12 | — |
| `build/` | `dotnet-build.log` (0 errors, 0 warnings) | 2026-12-11 23:51 | HISTORICAL (the current build log is in `historical/review-20261212/build.log`) |
| `historical/rules/` | `rules-U1-U25-rerun.log` (25/25), `hint-server-contract-rerun.log` (25/25) | 2026-12-11 23:51 | HISTORICAL (before the generated-board tests; current in `historical/review-20261212/rules-tests.log`) |
| `historical/rules-and-hint/` | Earlier rules and hint-contract logs (same counts) | 2026-12-11 (earlier) | HISTORICAL |
| `historical/final-rerun-20261211/` | Re-run of the rehearsal (3 modes), J4/J5, J6, P4, R6, R5 on HEAD `9ff5455`, fixed board | 2026-12-11 23:51 to 2026-12-12 00:03 | HISTORICAL (before the generated-board feature) |
| `historical/final-rerun-20261211/rehearsal-{success,validation,timeout}/` | `rehearsal-mansion.json`, HTTP and browser logs, hint log | 2026-12-11 | HISTORICAL |
| `historical/final-rerun-20261211/checks/` | `J4-J5/`, `P4/`, `R6/`, `R5/` result JSON and logs | 2026-12-11 / 12 | HISTORICAL |
| `historical/final-rerun-20261211/checks-*.log` | Full console output of the J4/J5/J6/P4/R6 run and the R5 run | 2026-12-12 | HISTORICAL |
| `historical/final-rerun-20261211/checks-attempt-01-shell-quoting-error.log` | Record of a failed first attempt (my shell command split a path with a space). No check ran | 2026-12-12 | not evidence of a test result |
| `historical/final-rerun-20261211/hint-service/` | Hint-service log from the screenshot stack | 2026-12-11 | HISTORICAL |
| `api/` | `api-transcript.txt` (real requests and responses on the fixed board), `api-transcript.sh` (the script that made them) | 2026-12-11 | HISTORICAL (the transcript is of the classic board; the generated-board API is covered by H17–H24) |
| `database/` | `schema.txt` (schema and migration names only) | 2026-12-11 | PASS (no schema change since; the stored value format changed, see the final report) |
| `checks/` | Earlier check outputs: `J4-J5/`, `J6/`, `P4/`, `R6/`, `R5/`, `retired-row/`, `retired-row-rerun-phase3/` | 2026-12-11 (earlier) | HISTORICAL |
| `release-workflow/` | Local Podman pipeline, select, sync, check and stop records | 2026-12-11 (earlier, on identical code) | HISTORICAL |
| `r7-rollback/` | R7 rollback drill: `r7-result.json`, README, drill script, logs, pipeline results, v2 patch | 2026-12-11 | PASS (limited to release-label change); **not re-run** in the 2026-12-12 pass. The known-good image does not use the generated-board code |
| `telemetry/` | Not a separate folder. R5 records are in `historical/review-20261212/checks/`, `historical/final-rerun-20261211/checks/R5/` and `checks/R5/` | — | PASS from source; container NOT RUN |

## Not in this folder

- Legacy 3×3 evidence: (legacy 3×3 record, removed 2026-12-14).
- Pre-migration Mansion runs (historical, before the 3×3 code was removed): `../pre-migration-mansion/`.
- Database files under `release-workflow/pipeline-logs/*/data/` exist on disk but are gitignored and not committed.
- The scratch databases and rehearsal workspaces of the 2026-12-12 pass are in `projects/p5/work/` (outside the repository, gitignored). Only logs and result JSON were copied here.

## Requirements with no evidence here

- Screens 14–20 (database, hint status, container, pipeline, rollback, telemetry dashboard, test results): NOT CAPTURED. Reasons in [SCREENSHOT-INDEX.md](SCREENSHOT-INDEX.md).
- Generated-board win, locked-door and loss screens: not captured in either package. The win path is covered by H18 in the HTTP suite. The win, locked door and loss screens shown in the 2026-12-14 package are on the classic board.
- Container-level telemetry, Argo CD, Git remote, classroom Service: NOT RUN.
