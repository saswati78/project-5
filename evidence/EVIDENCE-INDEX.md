# Evidence index

Written for: the facilitator and reviewers checking the Haunted Mansion (5×5) submission.
Paths are relative to `projects/p5/source/`.

Three folders. Only `mansion-only/` supports Mansion acceptance claims.

| Folder | What it holds | Status for acceptance |
|---|---|---|
| [mansion-only/](mansion-only/) | Results from the Mansion-only code (based on commit `35bb11f` plus the uncommitted Mansion-only migration) | **Used for acceptance**; see [../docs/ACCEPTANCE-REPORT.md](../docs/ACCEPTANCE-REPORT.md) |
| [pre-migration-mansion/](pre-migration-mansion/) | Mansion results from before the 3×3 code was removed | **Historical**. Not used for any current status |
| [archive-treasure-hunt-3x3/](archive-treasure-hunt-3x3/) | Legacy 3×3 Treasure Hunt results | **Legacy 3×3. Excluded from Mansion acceptance** |

## mansion-only/

| Path | Contents | Command that produced it | Result |
|---|---|---|---|
| `rules-and-hint/rules-mansion-U1-U25.log` | Rules tests | `dotnet test Rules.Mansion.Tests/Rules.Mansion.Tests.csproj -c Release` (run in the release scratch copy) | Passed 25/25 |
| `rules-and-hint/hint-server-J-contract.log` | Hint service contract tests | `npm test` in `hint-server/` | pass 25, fail 0 |
| `rehearsal-success/`, `rehearsal-validation/`, `rehearsal-timeout/` | `rehearsal-mansion.json`, `tests-mansion.log`, `browser-mansion.log` | `python3 checks/mansion_rehearse.py --hint-mode <success\|validation\|timeout> --workspace <dir>` | HTTP 17/17, browser 18/18 in each mode; hint source `model`, `fallback`, `fallback` |
| `checks/J4-J5/` | Hint service down and malformed hint replies (`mansion-hint-failure.json`, `browser-hint-down.log`) | `checks/mansion_hint_failure_check.py` | `passed: true`, 39 checks; browser hint-down 9/9 |
| `checks/J6/` | Hint envelope contract (wall or locked door suggestions) | `checks/mansion_hint_contract_check.py` | 13/13 |
| `checks/P4/` | Schema, no new migration (`schema-evidence.json`) | `checks/mansion_schema_check.py --base main` | 11/11 |
| `checks/retired-row/` | Stored `reference` row returns 410 `BOARD_RETIRED`; row unchanged (`retired-row-evidence.json`) | `checks/mansion_retired_row_check.py` | 10/10 |
| `checks/R6/` | Restart keeps the session (`mansion-restart-evidence.json`) | `checks/mansion_restart_check.py --port 5072` | 16/16 |
| `checks/R5/` | Telemetry from the API run from source with the collector (`telemetry-mansion.json`, `grafana-queries.json`) | `checks/mansion_telemetry.py` | 11/11; **not** the release container |
| `release-workflow/` | Isolated release run: `pipeline-result.json`, `pipeline-logs/`, `deployment-001.json`, `mansion-check-001.json`, `mansion-check-002.json`, `*.sync.log`, `*.check.log`, `*.stop.log`, `deployment-configuration.yaml` | `release/p5_release.py` subcommands `init`, `pipeline`, `select`, `sync`, `check`, `stop` | Pipeline PASS; select, sync, check, stop exit 0 |

Not in this folder (NOT RUN or NOT VERIFIED): R7 rollback, container telemetry, Argo CD, Git remote, classroom Service, human items. See the acceptance report, section 5.

## pre-migration-mansion/ (historical)

Results from Mansion runs before the 3×3 code was removed: `candidate-e82e4f2084df/`, `r2-mansion/`, `r5-mansion-telemetry/`, `tests/`, and `R2-R5-R7-SUMMARY.md`. They show the earlier state of the code and are kept for the record. They are not the evidence for the current release. See [pre-migration-mansion/README.md](pre-migration-mansion/README.md).

## archive-treasure-hunt-3x3/ (legacy, excluded)

The 3×3 Treasure Hunt results: R1 reference rehearsal, R3 known-good provenance, R7 reference rollback, the P1 legacy reference row test, and the reference rules logs. Kept unchanged. Not evidence for Mansion. See [archive-treasure-hunt-3x3/README.md](archive-treasure-hunt-3x3/README.md).
