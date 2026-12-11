# P5 evidence folder

Written for: the reviewer who needs to find a specific artefact. The criteria-by-criteria index is
[../starter/evidence-index.md](../starter/evidence-index.md). The exact commands and exit codes are in
[command-log.md](command-log.md).

| Folder or file | What it holds |
|---|---|
| `01-before-observations/` | Failing or incomplete observations on the **unmodified** supplied source: hint matrix 10/16, browser completion 5/8, browser reload 0/3, and the two already-correct checks (hint unavailable, layout) |
| `02-supplied-baseline/` | Supplied W5.10 checkpoint before changes: HTTP runner, rehearsal summary and browser log (all passing) |
| `final-20261211-0510/` | **Final verification on committed HEAD `486d86a`**: build with warnings as errors, rules xUnit, HTTP runner, hint matrix, four browser scenarios, supplied rehearsal in three hint modes. `exit-codes.txt` lists every step |
| `browser-reload-missing-0513/` | Missing-session recovery browser scenario (added after the main pass; same HEAD). 4/4 |
| `03-release/` | Release: `release-02-logs/` (init, pipelines, select, sync, check for every step), `deployments/` (4 records: runtime image ID equals pipeline image ID), `checks/` (4 functional checks, including the retained-session check after each image change), `pipeline-*/result.json` (known-good and candidate), `superseded-release-01-logs/` (first attempt, kept for transparency) |
| `04-restart/` | Stop/restart: `restart-evidence.json` (field-by-field comparison and database rows), `serve-run1.log`, `serve-run2.log` (retained database reused; migration step) |
| `05-telemetry/` | Telemetry: `telemetry-run.log`, `grafana-query.json` (Grafana data-source response for the failed request), `api.log` (JSON action logs), `action-spans.jsonl` (collector records), `containers.log` (Loki and Grafana pod) |
| `06-source-history/` | Git logs of the working copy, release source and release configuration |
| `samples/deployed-candidate-api-samples.txt` | Real request and response pairs from the running candidate: 200, 409 `ILLEGAL_ACTION`, 400, 409 `GAME_COMPLETE`, unchanged GET, hint fallback |
| `screenshots-candidate/` | Running candidate in Chromium: new game, won state with move controls disabled, state restored after refresh, 360px layout |
| `grafana/grafana-hint-request-evidence-failed-action.png` | Grafana "Hint request evidence" dashboard filtered by the failed request ID |

Note on paths: the logs record absolute paths from this machine. Workspaces under `../work/` hold the
databases and build logs; they are kept but not copied here, to keep this folder small.
