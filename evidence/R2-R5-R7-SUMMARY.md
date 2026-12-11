# Haunted Mansion release evidence: R2, R5, R7

Written for: the project owner and reviewer. Source commit for R2, R5 and R7: `22935de` on `haunted-mansion`
(evidence files were committed after it; they do not change the build).

## Results

| Req | Result | Key values |
|---|---|---|
| R2 Mansion rehearsal, success / validation / timeout | PASS, PASS, PASS | Mansion HTTP 17/17 each mode; browser 18/18 each mode; hint source `model` / `fallback` / `fallback` as expected; hint state unchanged; restart keeps the stored envelope |
| R1 reference rehearsal (regression, supplied `run.py rehearse`, unchanged) | PASS in all three modes | HTTP 53 ok each mode; browser 10 ok each mode; restart equal |
| R5 Mansion telemetry | PASS (11 of 11 checks) | accepted `r5-acc-492228554238` HTTP 200, Grafana status 200 outcome `accepted`; failed `r5-fail-660497b797c9` HTTP 500 `SAVE_FAILED`, Grafana status 500 outcome `rejected`, traceId `33e247afd90c55ebc80061131423174b`; stored state after failure = last confirmed state |
| R7 Mansion rollback to known-good | PASS on the core criterion; strict envelope equality FAILS (see limitation) | known-good image ID verified; GET session 200; core fields and identifiers equal; `hasKey`, `doorOpen`, `ghostsEncountered` dropped by the old image; old image returns 404 for `/api/boards/mansion-5x5` and `/mansion.html` |
| Candidate sync (new image for R2/R5) | PASS, exit 0 | both release checks PASS; retained reference and Mansion sessions equal their saved envelopes |

Supporting suites run on the same code: rules 14/14 (reference) and 25/25 (Mansion); hint-server contract 25/25;
mansion browser checks 18/18 in each R2 mode.

## Exact commands and exits

- `python3 checks/mansion_rehearse.py --hint-mode {success,validation,timeout} --workspace .../work/r2-mansion-<mode>-01` → exit 0 each.
- `python3 <package>/run.py rehearse --source <source> --workspace .../work/r1-reference-<mode>-01 --hint-mode <mode>` → exit 0 each.
- `python3 release/p5_release.py pipeline --workspace .../work/mansion-release-01` → exit 0, result passed.
- `python3 release/p5_release.py select --workspace .../work/mansion-release-01 --image localhost/academy-w5-api:mansion-candidate-e82e4f2084df` → exit 0.
- `python3 release/p5_release.py sync --workspace .../work/mansion-release-01` → exit 0.
- `python3 checks/mansion_telemetry.py --workspace .../work/r5-mansion-telemetry-01` → exit 0.
- `python3 checks/mansion_rollback_check.py --workspace .../work/r7-mansion-rollback-01 --session-id 6069cadf771e4a6ea050b71897fb8056 --saved-envelope .../work/mansion-release-01/retained-session-mansion.json` → exit 0.

## Images and identities

- Candidate image: `localhost/academy-w5-api:mansion-candidate-e82e4f2084df`, image ID
  `6788b9cabd1e955d7e118df62e459cb0a1b134d603f4b9b942219424e82d96dd`, source commit `e82e4f2084dff5dbcd3a06c657e0d53556d00dad`
  (copy of `22935de`), configuration revision `7a627169abc597027cef5a25e46a216db6e62f1b`.
- Previous candidate (pre-R5): `localhost/academy-w5-api:mansion-candidate-1f88838db95b`, ID
  `9d54fe569204be98f040e5e6a7c70bfb50d3f4c0f9082a14f0e6dfe00be5307a` (kept, not deleted).
- Known-good (rollback) image: `localhost/academy-w5-api:known-good-6ec2de92c9ca`, ID
  `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5`. Matches `PROJECT-STATUS.md`.
- Hint image used by the candidate: `localhost/academy-w5-hint:src-5d3e81b4af44` (label matched; contract 25/25).

## Pod and data

- Candidate pod `academy-w5-rel-e248d86f` on `127.0.0.1:56781` is running the new candidate image. Health 200,
  `X-Lab-Release: mansion-candidate`. Its retained volume `academy-w5-rel-e248d86f-data` was reused, not reset.
- Retained data snapshot before the sync: `work/mansion-retained-snapshot-r5/data-volume.tar`,
  SHA-256 `d47ca090d162712ad130381270235f86704853cd9f251a887f8aa5a93e458a34`.
- R7 database copy (separate): `work/r7-mansion-rollback-01/data/` (game.db, -wal, -shm), exported from the volume
  with `podman volume export` (tar SHA-256 `2dd6bdbf0b3218ef30f9ccaeac1dd134eda3ce5221f977bbe0c1ff6ad512151e`).
  The same tar hash appeared for an earlier manual export, so the volume did not change between the two exports.
- The known-good container ran only on the copy and was removed (`oldContainerRemoved: true`).

## Pods and processes not touched

- Reference-only pod `academy-w5-rel-71ca6844` (port 59765): running, not changed.
- Telemetry pod `academy-w5-tel-f11a0e9c-*` and pod `academy-w5-rel-9e0a8921-*` (port 39521): owned by other sessions; not changed.
- R5 started its own Loki and Grafana pod (`academy-w5-tel-4c695661`) and removed it at the end.

## Limitations (please read)

1. **R7 strict comparison fails.** The known-good image returns the Mansion session with HTTP 200, and the core
   fields (position, movesRemaining, score, collected, status) and identifiers match the saved envelope. It drops
   `hasKey`, `doorOpen` and `ghostsEncountered`, because its state type does not know them. Under the approved
   definition ("can still retrieve the stored Mansion session through GET") this is met, but the strict envelope
   comparison is not. Needs your decision on whether this counts as a pass.
2. **R7 was a container rollback on a copy.** The candidate pod was not rolled back with `select` and `sync`, because
   that would replace the live candidate's data path. The pod-level rollback mechanism was shown for the reference
   game earlier (`PROJECT-STATUS.md` line 81). The candidate itself was never stopped; it was re-checked with GET and
   matched the saved envelope.
3. **R5 ran the Mansion source from the same commit, not the candidate container.** The release pod has no
   `COLLECTOR_URL`, so its actions are not exported to the collector. The telemetry check therefore starts the same
   commit's API with the collector wired in. Image and pod identity are recorded separately above.
4. **R2 browser checks ran in headless Chromium only**, at 1280 px and 360 px.
5. **Hint "human usefulness" judgements** (the three human judgements in the brief) are not part of R2 and are not
   recorded here.

## Evidence paths (in this repository, `evidence/`)

- `r2-mansion/{success,validation,timeout}/`: `rehearsal-mansion.json`, `tests-mansion.log`, `browser-mansion.log`.
- `r1-reference/{success,validation,timeout}/`: `rehearsal.json`, `tests.log`, `browser.log`.
- `r5-mansion-telemetry/`: `telemetry-mansion.json`, `grafana-queries.json`, `action-spans.jsonl`, `api.log`, `run.log`.
- `r7-mansion-rollback/`: `rollback-mansion.json`, `run.log`.
- `candidate-e82e4f2084df/`: `pipeline-result.json`, `pipeline.log`, `sync.log`, `deployment.json`, `check-005.json`, `mansion-check-005.json`.
