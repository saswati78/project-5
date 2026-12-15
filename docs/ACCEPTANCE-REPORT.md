# Acceptance report: Haunted Mansion Mystery (5×5), Mansion-only release

> **Superseded.** The current results are in [FINAL-ACCEPTANCE-REPORT.md](FINAL-ACCEPTANCE-REPORT.md) (2026-12-14 pass). The statuses below are from an earlier pass and are kept as a record. Do not use them as current status.

Written for: the facilitator and the reviewer of this P5 submission.

Status words: **PASS** (a log or record in `evidence/mansion-only/` shows it), **PARTIAL** (some of it is shown),
**FAIL**, **NOT RUN** (not executed in this release), **NOT VERIFIED** (no evidence can exist here, or a human must act),
**NOT APPLICABLE** (the requirement only made sense for the retired 3×3 Treasure Hunt; reason given).

Release under test: branch `haunted-mansion`, working tree of commit `35bb11f` plus the uncommitted Mansion-only
migration. The scratch copy used for the release run is commit `0310a43` (same code; see section 6).
Board: `mansion-5x5` only. Earlier results from before the migration are in `evidence/pre-migration-mansion/` and are
**historical**; they are not used for any status below unless a new run repeated them.

## 1. Summary

| Area | Status |
|---|---|
| Rules (U1–U25) | PASS, 25/25 |
| HTTP API (H1–H16, J7) | PASS, 17/17 in each of three hint modes |
| Hint service (J1–J7) | PASS (J1–J3, J7 in rehearsals; J4, J5 and J6 in dedicated checks) |
| Browser (B1–B15, incl. B9b–d) | PASS, 18/18 in each of three hint modes, headless Chromium only |
| Persistence and restart (P3, R6) | PASS, 16/16 |
| Schema (P4) | PASS, 11/11 |
| Stored-row safety (retired board) | PASS, 10/10 (replaces P1) |
| Telemetry (R5) | PARTIAL: PASS 11/11 from source with the collector; the release container was not exported (see R5 below) |
| Release pipeline, select, sync, check (R4) | PASS in an isolated workspace (local Podman) |
| Known-good rollback (R7) | NOT RUN |
| Argo CD, Git remote, classroom Service | NOT VERIFIED |
| Human requirements (team, reviews, judgements, demonstrations) | NOT VERIFIED |

## 2. Requirements R1–R7

| ID | Requirement | Status | Evidence | Limitations |
|---|---|---|---|---|
| R1 | Reference rehearsal in three modes | NOT APPLICABLE | Reference rehearsal removed with the 3×3 game. Historical record: (legacy 3×3 record, removed 2026-12-14) | The Mansion rehearsal (R2) replaces it |
| R2 | Mansion rehearsal in three modes (HTTP, hint, browser, restart) | PASS | `evidence/mansion-only/rehearsal-{success,validation,timeout}/`: HTTP 17/17, browser 18/18, hint HTTP 200 with source `model`, `fallback`, `fallback` respectively (`rehearsal-mansion.json`) | Browser headless Chromium only |
| R3 | Known-good image provenance (reference) | NOT APPLICABLE | Historical record (legacy 3×3 record, removed 2026-12-14) (the 3×3 known-good image) | No reference image exists in this release. A Mansion known-good image is part of R7 (NOT RUN) |
| R4 | Release check for Mansion | PASS | `evidence/mansion-only/release-workflow/`: `mansion-check-001.json` (6 checks, sync) and `mansion-check-002.json` (standalone `check`), both PASS | Local Podman only |
| R5 | Telemetry: one accepted and one failed action, correlated in Grafana | PARTIAL | `evidence/mansion-only/checks/R5/`: 11/11 checks PASS (accepted action and injected save failure, each with a trace ID; stored state unchanged) | Run from the API built from source with the collector attached. **Not** in the release container, which has no `COLLECTOR_URL`. Container telemetry NOT VERIFIED |
| R6 | Stop and restart keep the same session | PASS | `evidence/mansion-only/checks/R6/`: 16/16 (session envelope equal before and after restart; a move after restart costs one move) | Process restart on one machine |
| R7 | Rollback to a known-good image; stored data readable | NOT RUN | The earlier R7 (reference known-good image) is historical: (legacy 3×3 record, removed 2026-12-14). No Mansion known-good record exists yet | See section 5. Needs two Mansion images and your approval |

## 3. Mansion tests

### 3.1 Rules (U1–U25)

| Test | Result | Evidence |
|---|---|---|
| U1–U25 (`Rules.Mansion.Tests`) | PASS, 25/25 | `evidence/mansion-only/historical/rules-and-hint/rules-mansion-U1-U25.log`; also in the release pipeline log |

### 3.2 HTTP (H1–H16, J7)

| Test | Result | Evidence |
|---|---|---|
| H1–H16, J7 (`Tests.Mansion`) | PASS, 17/17 in each mode | `evidence/mansion-only/rehearsal-*/tests-mansion.log` (`PASS 17 FAIL 0`) |

H14 (save failure keeps the last confirmed state) is in this suite and in R5.

### 3.3 Hint service (J1–J7)

| Test | Result | Evidence |
|---|---|---|
| J1 success (`model`), J2 timeout and J3 validation (`fallback`), each with state unchanged | PASS | `evidence/mansion-only/rehearsal-*/rehearsal-mansion.json` |
| J4 service stopped: 503 `HINT_UNAVAILABLE`, state unchanged; page shows the unavailable message; a move is still accepted | PASS | `evidence/mansion-only/checks/J4-J5/`: API checks and browser 9/9 |
| J5 malformed or contract-violating reply: 503, state unchanged | PASS | `evidence/mansion-only/checks/J4-J5/mansion-hint-failure.json` (`passed: true`; J4 and J5 together 39/39 checks) |
| J6 envelope suggests a wall or locked door: 503 | PASS, 13/13 | `evidence/mansion-only/checks/J6/` |
| J7 hint after win or loss: `hint: null` | PASS | HTTP suite (`evidence/mansion-only/rehearsal-*/tests-mansion.log`) |
| Hint service unit contract (25 tests, including a guard that no hint file imports `treasure-rules`) | PASS, 25/25 | `evidence/mansion-only/historical/rules-and-hint/hint-server-J-contract.log` |

Human judgement of hint usefulness is NOT VERIFIED (section 5).

### 3.4 Browser (B1–B15)

| Test | Result | Evidence |
|---|---|---|
| B1–B15 including B9b, B9c, B9d (18 tests) | PASS, 18/18 in each of success, validation and timeout modes | `evidence/mansion-only/rehearsal-*/browser-mansion.log` |

Notes: B11 was replaced in this release (the root address opens the Mansion page; the reference-page scenarios were removed).
Browser evidence is headless Chromium only (Playwright 1.61.0). Wording differences from the test plan are listed in section 7.

### 3.5 Persistence and schema (P1–P5)

| Test | Result | Evidence |
|---|---|---|
| P1 legacy reference row | NOT APPLICABLE (reference retired). Replaced by the retired-row check below | historical (legacy 3×3 record, removed 2026-12-14) |
| Retired-row safety: a stored `reference` row gives 410 `BOARD_RETIRED` on GET, action and hint; the row's raw bytes are unchanged; a Mansion session still works on the same database | PASS, 10/10 | `evidence/mansion-only/checks/retired-row/` |
| P2 reference unchanged | NOT APPLICABLE (no reference gameplay remains) | — |
| P3 Mansion survives restart | PASS, 16/16 (same run as R6) | `evidence/mansion-only/checks/R6/` |
| P4 schema: no new migration; `Sessions` columns `SessionId`, `BoardId`, `StateJson` | PASS, 11/11 | `evidence/mansion-only/checks/P4/schema-evidence.json` (migrations identical to `main`) |
| P5 failed write keeps the last confirmed state | PASS | H14 (HTTP suite) and R5 (stored state equal after the failure) |

### 3.6 Retired-board behaviour (new API behaviour)

- A stored `reference` row returns 410 `BOARD_RETIRED`. It is never read as Mansion and never changed.
- `GET /api/boards/reference` and `POST /api/sessions` with `reference` return 404.
- This is a new error code. It is documented in `docs/API-CONTRACT-MANSION.md` (section "Retired boards").

## 4. Release workflow (local Podman)

Run in an isolated workspace, `work/mansion-only-release-01`, from a scratch copy of the working tree:

| Step | Result | Evidence |
|---|---|---|
| `init --from <scratch repo> --branch main` | PASS | `work/mansion-only-release-01/` |
| `pipeline`: Mansion rules, hint npm tests, Mansion HTTP, hint contract (J6), restart (R6), publish, image | PASS, every stage exit 0 | `evidence/mansion-only/release-workflow/pipeline-result.json`, `pipeline-logs/` |
| Image | `localhost/academy-w5-api:mansion-candidate-e83e71212043`, ID `004f2f337dda4440d90bdd14d3ad892c41169aca3c0b4595f2145179cd7bfa9d` | `pipeline-logs/image.log` |
| `select` | exit 0 | `release-workflow/pipeline-result.json` |
| `sync` (local reconcile, Recreate) | exit 0; ready; health release `mansion-candidate`; Mansion check PASS 6/6 | `release-workflow/deployment-001.json`, `mansion-check-001.json`, `mansion-only-release-01.sync.log` |
| `check --board mansion-5x5` | PASS | `mansion-check-002.json`, `mansion-only-release-01.check.log` |
| `stop` | exit 0; retained storage kept | `mansion-only-release-01.stop.log` |

The other running pods (ports 56781, 59765, 41905, 39521) were checked before and after and still returned 200.
They were not changed.

Limitations:
- **Local reconcile on Podman only.** The Argo CD and classroom Git path (`W5_GITOPS_REMOTE`) was not run.
- **Hint image** is built from `hint-server/` only.
- **No classroom Service** was verified.
- The rollback (R7) was not run (section 5).

## 5. Not done, and why

| Item | Status | Reason and what is needed |
|---|---|---|
| Known-good rollback (R7): select the old image, keep the session readable, restore the candidate | NOT RUN | Needs a Mansion known-good image (v1) and a different candidate (v2). v2 needs a real code change or a label-only change, and building both images is your approval |
| Container-level telemetry (R5 in the release pod) | NOT VERIFIED | The release pod has no collector wiring. Needs a decision to wire it |
| Argo CD, Git remote, classroom Service | NOT VERIFIED | Facilitator-supplied; not available here |
| Three hint-quality judgements | NOT VERIFIED | Human judgement; none recorded |
| Individual demonstrations; peer replay of the handover | NOT VERIFIED | Human; no named learners |
| Team ID, member names, individual contributions, owners and timeboxes | NOT VERIFIED | Human; left blank in the checklist |
| Second-learner review | NOT VERIFIED | Human |

## 6. Git and scope

- Branch `haunted-mansion`. `main` is not changed (`eb484cc`).
- Working tree: deletions of the 3×3 code and tests, new Mansion files, evidence moved into labelled folders. Nothing has been committed or pushed in this pass (see the final report).
- Supplied files: `assets/integrated-release/` was read only (imported read-only by the P5 scripts). `run.py` and `release.py` were not modified. The P5 brief was not modified.

## 7. Known limitations

1. The supplied course integration was built around the 3×3 reference game. The Mansion-only project does **not** use the supplied `run.py test`, `run.py rehearse` or `release.py sync` for Mansion; P5-owned equivalents do. The brief's rule for alternative games (a facilitator-prepared adapter) has **not** been confirmed by the facilitator, so this project must not be presented as the supported adapter.
2. R5 telemetry was run from source, not from the release container (PARTIAL).
3. R7 rollback was not run (NOT RUN).
4. Browser tests are headless Chromium only.
5. Local Podman only; no Argo CD, Git remote or classroom Service.
6. Wording differences between the test plan and the page (decide whether to change the plan or the page; the browser checks follow the page):
   - B6: the plan says "MYSTERY SOLVED"; the win panel says "You escaped the mansion" and "Final score 34" (`checks/browser/mansion.mjs`, around line 219).
   - B6: the plan says collected clues are listed; the page shows a count ("3 of 3") (`mansion.mjs`, around line 217).
   - B9: the plan says "Detective's Journal"; the hint button reads "Get a hint" (`Api/wwwroot/mansion.html`, line 92).
7. Git history still contains the 3×3 code (on `main` and in earlier `haunted-mansion` commits). Removing it from history would rewrite history, which this project does not do.
