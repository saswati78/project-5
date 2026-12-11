# Haunted Mansion evidence index

Written for: the project owner and the facilitator reviewing the P5 submission.
Branch `haunted-mansion`. Paths are relative to the repository root (`projects/p5/source/`).
Status words: PASS, PARTIAL, FAIL, NOT VERIFIED. A status is PASS only when a log or JSON record in this
folder (or a named record outside it) shows the result.

Last update: 2026-12-11, gap-closure pass (J4, J5, J6, P4, U1–U25 evidence, R3 provenance).

## 1. Gap closure results (this pass)

| ID | Requirement | Status | Result | Evidence | Limitations |
|---|---|---|---|---|---|
| J4 | Hint service stopped: 503 `HINT_UNAVAILABLE`, state unchanged | PASS | API: 503, code `HINT_UNAVAILABLE`, requestId present, stored state unchanged, move east still accepted (26 to 25). Browser: real page shows "The hint service is unavailable. The game is unchanged.", 9/9 | `evidence/tests/J4-J5-hint-failure/run-log.txt`, `mansion-hint-failure.json`, `browser-hint-down.log`, `api-j4.log` | Nothing was stopped. The outage is a port with no listener (connection refused). Headless Chromium only. The page check is a separate script; the existing `mansion.mjs` is unchanged |
| J5 | Malformed or contract-violating hint reply: 503 (not 500), state unchanged | PASS | 13 malformed cases (3 unparseable or wrong JSON shape, 9 contract violations, 1 service HTTP 500), each reached the service and returned 503 `HINT_UNAVAILABLE`; state unchanged in all. 2 controls (valid model hint, valid fallback) returned 200. 39/39 checks | `evidence/tests/J4-J5-hint-failure/run-log.txt`, `mansion-hint-failure.json` (`j5`, `j5ApiWarnings`: malformed 3, violatedContract 9, returnedStatus 1) | Fake hint service only; no live model. The first run (`earlier-run-01/`) counted log text twice; the counts were corrected and the check was rerun. Pass/fail results were identical |
| J6 | Envelope suggests a wall or locked door: 503 (contract check) | PASS | Rerun on the committed code: 13/13 | `evidence/tests/J6-hint-contract/run-log.txt`, `api.log`. Earlier run: `evidence/tests/J6-hint-contract/earlier-run/` | Fake hint service |
| P4 | Schema and migration check | PASS | Migrations identical to `main` (blob hashes equal; `git diff` empty). Fresh database after `--migrate`: tables `Sessions`, `__EFMigrationsHistory`, `__EFMigrationsLock` (EF Core's lock table). `Sessions` columns: `SessionId` TEXT PK NOT NULL, `BoardId` TEXT NOT NULL, `StateJson` TEXT NOT NULL. Migration history: `20261010222958_InitialSessions` only. Reference row has no `hasKey`; Mansion row has it. 14/14 | `evidence/tests/P4-schema/run-log.txt`, `schema-evidence.json`, `migrate.log` | Read from a new database created by the run, not from the retained database (by design). The first run (`earlier-run-01/`) failed on my own expectation (it did not list `__EFMigrationsLock`); the expectation was corrected, not the product |
| U1–U25 | Mansion rules (xUnit) | PASS | Rerun from a clean `git archive HEAD`: Rules.Mansion.Tests 25/25. Reference Rules.Tests 14/14. Hint server `npm test` 25/25 | `evidence/tests/U-rules/rules-mansion-full.log`, `rules-reference-full.log`, `hint-server-full.log`. Earlier run: `evidence/tests/U-rules/earlier-run-2026-12-11/` | The U-test IDs are the test names in the Mansion rules project; this folder records the suite totals |
| R3 | Known-good image provenance | PARTIAL | The known-good source tree equals `main` commit `aed488b` (identical tree hash `2a8b82e0…`). The commit ID recorded by the release (`6ec2de92…`), and in the image label, is **not in this repository**. It exists only in the release workspace's own repository | `evidence/R3-known-good-provenance/README.md` (full detail), `known-good-source-6ec2de92.tar` + `.sha256`, `release-init.log`, `pipeline-known-good-result.json`, `known-good-image-labels.txt` | See section 4, item 1 |

## 2. Earlier evidence now preserved in the repository

Copied from `projects/p5/work/` and `/tmp` (originals not deleted). Test results are as recorded in the logs.

| ID | Requirement | Status | Result | Evidence | Limitations |
|---|---|---|---|---|---|
| P1 | Reference `StateJson` written by `main` loads under the new code | PASS | 9/9. Main wrote the session, the new code read it, state keeps only the five reference fields after a move west | `evidence/tests/P1-legacy-reference-row/run-log.txt`, `legacy-row-evidence.json`, `api-main.log`, `api-new.log` | Run earlier today, not rerun in this pass. The source copies made by that run are not committed (they are 300 KB of duplicate source) |
| P3 | Mansion session survives application restart | PASS | 16/16 | `evidence/tests/P3-R6-mansion-restart/run-log.txt`, `mansion-restart-evidence.json` | Same run as R6 (the test plan defines P3 and R6 with the same stop-and-restart procedure). Run earlier today |
| R6 | Stop and restart with the retained database: same session, every field equal | PASS | 16/16. Session envelope equal before and after `serve` restart; a move after restart costs one move (19 to 18) | `evidence/tests/P3-R6-mansion-restart/` (`serve-run1.log`, `serve-run2.log`, `api.log`, `hint.log`) | Local process restart on one machine |

## 3. Requirement and test status (full list)

| ID | Requirement | Status | Evidence | Limitations |
|---|---|---|---|---|
| U1–U25 | Mansion rules | PASS | section 1 | |
| H1–H16, J7 | Mansion HTTP suite (17 per mode) | PASS | `r2-mansion/{success,validation,timeout}/tests-mansion.log` | Supplied runner, unchanged |
| P2 | Reference game unchanged | PASS | `r1-reference/*/tests.log` (53 ok per mode); reference `index.html`, `app.js`, `client.js`, `styles.css` identical to `main` | |
| P5 | Failed write keeps last state | PASS | H14 in the HTTP suite; R5 telemetry run shows stored state equal to last confirmed | |
| J1 | Success hint on Mansion (`model`) | PASS | `r2-mansion/success/rehearsal-mansion.json` | |
| J2 | Timeout hint (`fallback`) | PASS | `r2-mansion/timeout/rehearsal-mansion.json` | |
| J3 | Validation failure hint (`fallback`) | PASS | `r2-mansion/validation/rehearsal-mansion.json` | |
| J4 | Hint service stopped | PASS | section 1 | |
| J5 | Malformed hint reply | PASS | section 1 | |
| J6 | Envelope suggests wall or locked door | PASS | section 1 | |
| J7 | Hint after win or loss | PASS | HTTP suite (J7) | |
| B1–B15 (incl. B9b, B9c, B9d) | Browser checks, Chromium | PASS 18/18 per mode | `r2-mansion/*/browser-mansion.log` | Headless Chromium. Wording deviations below |
| R1 | Reference rehearsal, three modes | PASS | `r1-reference/{success,validation,timeout}/` | Run from the branch source, not `main` |
| R2 | Mansion rehearsal, three modes | PASS (approved) | `r2-mansion/*/rehearsal-mansion.json` | Headless Chromium |
| R4 | `release.py check` for Mansion | PASS | `candidate-e82e4f2084df/mansion-check-005.json` (run inside `sync`) | A standalone `check --board mansion-5x5` run was not recorded |
| R5 | Telemetry, accepted and failed action | PASS (approved) | `r5-mansion-telemetry/` (accepted `r5-acc-492228554238`, 200, Grafana 200; failed `r5-fail-660497b797c9`, 500 `SAVE_FAILED`, Grafana 500, `rejected`) | Run from the API built from source with the collector attached, **not** the candidate container |
| R7 | Rollback via `select` and `sync`; candidate restored | PASS (approved) | `r7-release-workflow/` | Old image omits `hasKey`, `doorOpen`, `ghostsEncountered`; Mansion actions and page unsupported under that image (documented) |

Wording deviations from the test plan (not yet decided; the plan or the page must change):
B6 expects "MYSTERY SOLVED" (the page says "You escaped the mansion!"); B6 expects collected clues listed (the page shows a count); B9 expects "Detective's Journal" (the page says "Get a hint").

## 4. Limitations and open items

1. **R3 (known-good provenance).** The known-good source is identical in content to `main` commit `aed488b`.
   The release recorded commit `6ec2de92` (same tree, different commit object, with different author and date
   metadata). That object is not in this repository, so the recorded commit cannot be checked against `main`.
   Options, for your decision: accept the tree-hash match as provenance, or create a new known-good record that
   names `aed488b` (this needs a new pipeline run and an image rebuild, so it needs your approval first).
2. **R5** ran from source, not in the candidate container (approved, documented).
3. **R7** omits three Mansion fields under the old image (approved, documented).
4. **Headless browser only** for all browser evidence.
5. **No Argo CD, Git remote or classroom cluster** was used. Local Podman only.
6. **Earlier and superseded runs** are kept (`earlier-run*` folders) and are not used for any PASS.

## 5. Commands (exact)

Run from the repository root, `projects/p5/source`, with a new workspace directory each time. Each command writes
its own log in the workspace; the copies in this folder come from those logs.

```
# U1-U25 (rules) and reference rules, from a clean archive of HEAD
git archive HEAD | tar -x -C NEW_DIR
cd NEW_DIR && dotnet test Rules.Mansion.Tests -c Release --no-restore
cd NEW_DIR && dotnet test Rules.Tests -c Release --no-restore
cd NEW_DIR/hint-server && npm test

# J4 and J5 (API and browser, hint service stopped and malformed replies)
python3 checks/mansion_hint_failure_check.py --source . --workspace NEW_DIR

# J6 (envelope contract)
python3 checks/mansion_hint_contract_check.py --source . --workspace NEW_DIR

# P4 (schema and migrations)
python3 checks/mansion_schema_check.py --source . --base main --workspace NEW_DIR

# P1 (earlier run, not repeated in this pass)
python3 checks/legacy_row_check.py --source . --workspace NEW_DIR

# P3 and R6 (earlier run, not repeated in this pass)
python3 checks/mansion_restart_check.py --source . --workspace NEW_DIR --port 5072

# R3 (read-only git checks)
git -C WORK/release-02/source archive --format=tar -o known-good-source-6ec2de92.tar 6ec2de92c9ca243aca30cc764a2cf44a2669748e
git rev-parse HEAD^{tree}      # compare the known-good tree with each main commit's tree
```
