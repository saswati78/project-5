# R7 rollback drill (Haunted Mansion, Mansion only)

Written for: the facilitator and reviewers.

## Result

**PASS** (`r7-result.json`: `passed: true`, stop exit 0).

| Stage | Image (tag) | Image ID | Release header | Same session? | Envelope equal to stage 1 |
|---|---|---|---|---|---|
| 1 v1 (created, two moves) | `localhost/academy-w5-api:mansion-candidate-802b199d42c8` | `a3652b7a4af5b74bd188d062983baf973828fac9cef78ac09ff141f672d044c0` | `mansion-candidate` | session `7d439e18a3544172b08bf7e219c06c06` created | (reference) |
| 2 v2 upgrade | `localhost/academy-w5-api:mansion-candidate-r7-v2-c185e340bfa3` | `6510e43edf6ad9b9f722002984d60a9bb05bc40cc66377480bb7b57883e375fd` | `mansion-candidate-r7-v2` | yes | yes |
| 3 v1 rollback | as stage 1 | `a3652b7a…` | `mansion-candidate` | yes | yes |
| 4 v2 restore | as stage 2 | `6510e43e…` | `mansion-candidate-r7-v2` | yes | yes |

The session envelope at stage 1 (after two moves): position (1,3), `movesRemaining` 24, score 0, status `playing`. Each stage's selected image ID equals the running image ID in its deployment record.

## Two images, two source revisions

- **v1** = commit `4b6479d` (the Mansion-only migration) packaged into the workspace as `802b199d42c8…` (`git archive haunted-mansion`; the tree hash equals `4b6479d`).
- **v2** = v1 plus one test-only change: the release label in `Api/Program.cs` changed from `mansion-candidate` to `mansion-candidate-r7-v2`. Nothing else changed (`v2-test-only-change.patch`). The change is only in the isolated workspace, not in `haunted-mansion`, so the submission history is not changed. It does not alter any game rule, route, or response body beyond the `X-Lab-Release` header.

Pipeline results (both PASS, rules, hint contract, Mansion HTTP, J6 and R6 included): `pipeline-v1/result.json`, `pipeline-v2/result.json`, logs in `pipeline-*/pipeline.log`.

## Commands (in order)

```
python3 release/p5_release.py init --workspace work/r7-rollback-01 --from <repo> --branch haunted-mansion
python3 release/p5_release.py pipeline --workspace work/r7-rollback-01          # v1 -> PASS
# test-only v2 change committed inside the workspace source (see the patch)
python3 release/p5_release.py pipeline --workspace work/r7-rollback-01          # v2 -> PASS
python3 r7_drill.py      # select/sync v1, create session, two moves; select/sync v2; select/sync v1; select/sync v2; stop
```

`r7_drill.py` is in this folder. Its step logs are `*.select.log`, `*.sync.log`, `5-stop.log`, and `drill-log.txt`.

## Isolation

- Workspace `work/r7-rollback-01` with its own Podman pod (`academy-w5-rel-d75882ba`) and its own data volume. The volume was created by this workspace's first migration step. **It is a new database, not a copy of the retained database**, which was never read or written.
- The pod was removed by `stop` (exit 0). The volume was kept, as the supplied `stop` does.
- Other pods: `academy-w5-rel-*` (other workspaces), and the telemetry pod, were not touched. Endpoints 56781, 59765, 41905 and 39521 returned 200 after the drill.

## Caveats (stated plainly)

1. **Database file checksums are recorded but are not a state comparison.** The recorded `game.db` SHA-256 changed at every stage (in `r7-result.json`, `stages[*].db`). Reasons:
   - The database is SQLite in WAL mode. The `-wal` file is checkpointed when a container opens or closes, which rewrites `game.db`.
   - Each `sync` runs the supplied wrapper's Mansion check, which creates another session. The database therefore gained sessions during the drill (six in total, including one from an earlier aborted attempt; see below).
   The valid comparison is the drill session's envelope, which is equal at every stage.
2. **Aborted first attempt.** The first run crashed in my script (a deployment-record lookup that matched old evidence copies, and a plain-text health response parsed as JSON). It made no session and no rollback. Its log is kept as `drill-attempt-01-script-crash.log` and `drill-attempt-01-stdout.txt`. The script was fixed and the drill was re-run from stage 1; the reported result is the second run only.
3. The v2 change is a release label, so this drill shows a rollback between two *release* images that run the same game rules. It does not test a schema change or a rule change.
4. Local Podman only. Argo CD, the Git remote and the classroom Service were not used and are NOT VERIFIED.
5. Retained-database handling is outside this drill: nothing in it was changed.
