# R7 Mansion rollback records (moved from the removed 3×3 archive)

Written for: the instructor and reviewers.

These files were copied from the old mixed R7 folder (a legacy 3×3 record, removed 2026-12-14; it held `r7-release-workflow/` and `r7-mansion-rollback/`) on 2026-12-14. Only Mansion-specific files were kept. Each copy was checked against the original by SHA-256 before the original folder was removed.

Kept (Mansion):

| File | What it records |
|---|---|
| `r7-mansion-rollback/rollback-mansion.json`, `run.log` | Container-level rollback run for the Mansion session (superseded supplementary record). It starts the old image directly on a copy of the data. |
| `r7-release-workflow/retained-session-mansion.json` | The Mansion session envelope saved before the rollback. |
| `r7-release-workflow/r7-old-image-get.json` | GET of the Mansion session under the old image: 200, core fields equal, `hasKey`, `doorOpen` and `ghostsEncountered` omitted. |
| `r7-release-workflow/r7-candidate-restored-get.json` | GET of the Mansion session after the candidate was restored: strictly equal to the saved envelope. |
| `r7-release-workflow/checks/mansion-check-001.json` | The Mansion check record for the restored candidate. |
| `r7-release-workflow/pipeline-candidate/result.json` | Pipeline result for the Mansion candidate image. |
| `r7-release-workflow/deployments/deployment-002.json` | Deployment record that selected the Mansion candidate image. |
| `r7-release-workflow/release-state.json` | Release workspace state. |
| `r7-release-workflow/r7-release-01.pipeline-candidate.log`, `r7-release-01.sync-candidate.log` | Pipeline and sync logs for the Mansion candidate. |

Not kept (removed 2026-12-14, old 3×3 known-good baseline):

- The known-good image `localhost/academy-w5-api:known-good-6ec2de92c9ca`, its pipeline result, its deployment record (`deployment-001.json`), its sync log (`r7-release-01.sync-known-good.log`) and the containers log that mixed known-good and candidate steps.
- The reference session envelope (`retained-session.json`, board `reference`) and the reference check records (`checks/check-001.json`, `check-002.json`).

Consequence: the old image is no longer in this repository, so the compatibility statements in these files (the old image reads Mansion sessions, omitting three fields) are historical. They were true when recorded, but they cannot be re-verified from this repository. See [R2-R5-R7-SUMMARY.md](../../pre-migration-mansion/R2-R5-R7-SUMMARY.md).
