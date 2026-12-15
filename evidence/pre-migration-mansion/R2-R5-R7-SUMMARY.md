# Haunted Mansion release evidence: R2, R5, R7

Written for: the project owner and reviewer.
Branch `haunted-mansion`. R2 used source `22935de`; R5 used source `22935de` (API run from source, see below);
R7 used source `9001b6e` for the restored candidate. Evidence commits after these do not change the app.

> **Baseline removal note (2026-12-14).** The known-good baseline used by R1, R3 and the reference parts of R7 belonged to the old 3×3 Treasure Hunt project. It is the image `known-good-6ec2de92c9ca`, its pipeline result, its deployment record, its sync and container logs, the reference session `bb719fa0…` and the reference check records. Those files were removed from this repository on 2026-12-14 together with the rest of the 3×3 evidence. The statements below are the historical record of what was run on 2026-12-11. Their evidence is no longer in this repository, so the known-good and reference statements cannot be re-verified here. The claim that the old image reads Mansion sessions (GET 200, three Mansion fields omitted) was true when recorded; the image is not retained, so that compatibility is historical only and is not demonstrated by this repository. The Mansion-specific R7 files are kept in `mansion-only/r7-release-workflow-from-archive/` (see its README).

## Results

| Req | Result | Key values |
|---|---|---|
| R2 Mansion rehearsal (success / validation / timeout) | PASS, PASS, PASS (approved) | Mansion HTTP 17/17 each mode; browser 18/18 each mode; hint source `model` / `fallback` / `fallback` as expected; hint state unchanged; restart keeps the stored envelope |
| R1 reference rehearsal (3×3 legacy; **record removed 2026-12-14**, see note) | PASS in all three modes | HTTP 53 ok each mode; browser 10 ok each mode; restart equal |
| R5 Mansion telemetry (approved) | PASS, 11 of 11 checks | run against the API **from source** with the collector attached, **not inside the candidate release container** (see R5 note) |
| R7 Mansion rollback, release workflow (isolated workspace) | PASS on the approved criteria at the time (known-good phase record removed 2026-12-14, see note) | known-good `select` + `sync` PASS; old image GET returns the session (core fields and identifiers equal); three Mansion-only fields omitted and documented; candidate restored with `select` + `sync` PASS; candidate GET returns the **complete** session, strict equal |

Supporting suites on the same code: rules 14/14 (reference) and 25/25 (Mansion); hint-server contract 25/25.

## Gap closure (2026-12-11)

The full Mansion acceptance status, with paths and limitations, is in [EVIDENCE-INDEX.md](../EVIDENCE-INDEX.md).
(Link corrected 2026-12-14: the file is the current index at `evidence/EVIDENCE-INDEX.md`, rewritten after this 2026-12-11 pass. The text above describes the 2026-12-11 status; see the current index for later results.)
New in this pass: J4 hint service stopped (API and browser) PASS; J5 malformed hint replies PASS (13 cases, 2 controls);
J6 rerun PASS; P4 schema PASS (migrations identical to `main`); U1–U25 rerun PASS. R3 known-good provenance is
PARTIAL: the known-good source tree is identical to `main` commit `aed488b`, but the recorded commit `6ec2de92` is not in
this repository (the R3 known-good provenance record belonged to the old 3×3 project and was removed from this repository on 2026-12-14; see the baseline note at the top).

## R5 note (source run, not the candidate container)

The R5 telemetry check ran the Mansion API **built from the source** (commit `22935de`), with
`COLLECTOR_URL` set so actions reach the collector and Loki/Grafana. It did **not** run inside the candidate release
container. The candidate release pod does not have collector wiring, so its actions are not exported. The check
therefore shows the telemetry path for this commit's code, not the candidate container's telemetry.

## R7 detail: release workflow in an isolated workspace

Isolated workspace: `work/r7-release-01` (new, not the candidate workspace). Its pod `academy-w5-rel-4470ecff`
on `127.0.0.1:41905`. Retained data was copied into a **separate volume** `academy-w5-rel-4470ecff-data`
(`podman volume export` of the retained volume, then `podman volume import` into the new volume). The original
volume `academy-w5-rel-e248d86f-data` was only read by `podman volume export`.

Steps, in order:

1. `init --from <repo> --branch main` (reference-only source). Copied the passing known-good record
   `release-02/pipeline-6ec2de92c9ca…/result.json` (`passed: true`, image `localhost/academy-w5-api:known-good-6ec2de92c9ca`)
   into the workspace so `select` accepts it. Copied the retained `retained-session*.json` envelopes.
2. `select --image localhost/academy-w5-api:known-good-6ec2de92c9ca` → exit 0. Configuration commit `493eb421…`.
3. `sync` → **exit 0**. Runtime image ID `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5`
   (matches the recorded known-good ID). Health release `known-good`. Reference check PASS (includes "prior session
   bb719fa0… equals the retained envelope"). No Mansion check ran (reference-only source), so no Mansion request
   went to the old image from the sync.
4. **GET-only check of the old image** (`mansion-only/r7-release-workflow-from-archive/r7-release-workflow/r7-old-image-get.json`; the old image itself is not retained in this repository):
   - `GET /api/sessions/6069cadf771e4a6ea050b71897fb8056` → **200**.
   - Identifiers (`sessionId`, `boardId`, `id`) equal the saved envelope.
   - Core fields equal the saved envelope: `position` (1,4), `movesRemaining` 25, `score` 0, `collected` [], `status` playing.
   - **Omitted by the old image (documented):** `hasKey`, `doorOpen`, `ghostsEncountered`. Its state type does not know them.
   - `GET /api/boards/mansion-5x5` → 404. `GET /mansion.html` → 404.
   - No Mansion action and no Mansion hint request was sent to the old image.
5. Source replaced with the `haunted-mansion` tree (`9001b6e`, workspace copy `51f76ac`), committed in the workspace.
   `pipeline` → PASS. Candidate image `localhost/academy-w5-api:mansion-candidate-51f76acedf04`,
   image ID `f1c002ee8c16593e364dd59c458534e31403acaa36da547bf45dd9ea11adc5d0`.
6. `select --image localhost/academy-w5-api:mansion-candidate-51f76acedf04` → exit 0; `sync` → **exit 0**.
   Both checks PASS: reference (`retained-session.json`) and Mansion (`retained-session-mansion.json`).
7. **Candidate GET** (`mansion-only/r7-release-workflow-from-archive/r7-release-workflow/r7-candidate-restored-get.json`): `X-Lab-Release: mansion-candidate`.
   The returned envelope equals the saved envelope **strictly**, including `hasKey: false`, `doorOpen: false`,
   `ghostsEncountered: []`.

### R7 procedure issue found and fixed (recorded)

- The first `sync` on the known-good image failed: `SQLite Error 8: 'attempt to write a readonly database'`.
  Cause: `podman volume import` created the volume's root directory as `root:root`, so the `app` user (uid 1654)
  could not create SQLite's journal file. The original volume's root is `app:app 755`.
- Fix (isolated copy only): `chown 1654:1654 /data` on the new volume, as root, inside a container. The original
  volume was not changed.
- The failed attempt left a partial pod with the workspace's own name. It was removed before the rerun.
- The procedure now needs this `chown` step after any volume import. Recorded here, not in the supplied tools.

### Earlier container-level run (supplementary, superseded for R7)

`mansion-only/r7-release-workflow-from-archive/r7-mansion-rollback/` holds an earlier run that started the known-good image directly as a container on a
copy of the data. It gave the same GET result. It is kept for history only. The R7 result above comes from the
release workflow.

## Images and identities

- Candidate on the live pod `academy-w5-rel-e248d86f` (port 56781): `localhost/academy-w5-api:mansion-candidate-e82e4f2084df`,
  image ID `6788b9cabd1e955d7e118df62e459cb0a1b134d603f4b9b942219424e82d96dd`, source `e82e4f2`
  (copy of `22935de`), configuration `7a627169…`. Left running. Health 200, `mansion-candidate`.
- Restored candidate in the isolated workspace (port 41905): `localhost/academy-w5-api:mansion-candidate-51f76acedf04`,
  image ID `f1c002ee8c16593e364dd59c458534e31403acaa36da547bf45dd9ea11adc5d0`.
- Known-good: `localhost/academy-w5-api:known-good-6ec2de92c9ca`, image ID `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5`.
  Not altered.
- Previous candidate `localhost/academy-w5-api:mansion-candidate-1f88838db95b` (ID `9d54fe…07a`) kept, not deleted.

## Pods and data not touched

- Live Mansion candidate pod `academy-w5-rel-e248d86f` (56781) and its retained volume: not restarted or modified by R7.
- Reference-only pod `academy-w5-rel-71ca6844` (59765): running, `p5-candidate`, unchanged.
- Other sessions' pods `academy-w5-tel-f11a0e9c-*` and `academy-w5-rel-9e0a8921-*`: not touched.
- R5's own Loki/Grafana pod `academy-w5-tel-4c695661` was removed after the run.
- The R7 isolated pod `academy-w5-rel-4470ecff` (41905) is **still running** for review. Say if you want it stopped.

## Limitations

1. **Old image omits three Mansion fields.** Documented, not hidden. Under the old image the Mansion session is
   readable (GET 200), but `hasKey`, `doorOpen` and `ghostsEncountered` are missing. Mansion actions and hints are
   unsupported under that image, and the Mansion board and page return 404.
2. **R5 ran from source, not the candidate container** (see the R5 note above).
3. **The isolated R7 known-good phase used a reference-only source**, so the sync did not run the Mansion check. This
   was deliberate: the Mansion check would send Mansion requests to the old image.
4. **The live candidate on 56781 was not rolled back.** The rollback ran in the isolated workspace, which has its own
   copy of the data.
5. **R2 browser checks ran in headless Chromium only**, at 1280 px and 360 px.
6. **Known-good baseline evidence removed (2026-12-14).** The R1, R3 and known-good R7 records were 3×3 legacy evidence and are no longer in this repository. Statements that depend on them are historical only.

## Evidence paths (in `evidence/`)

- `r2-mansion/{success,validation,timeout}/`: `rehearsal-mansion.json`, `tests-mansion.log`, `browser-mansion.log`.
- (legacy 3×3 record, removed 2026-12-14): removed 2026-12-14 (legacy 3×3 record).
- `r5-mansion-telemetry/`: `telemetry-mansion.json`, `grafana-queries.json`, `action-spans.jsonl`, `api.log`, `run.log`.
- `mansion-only/r7-release-workflow-from-archive/r7-release-workflow/`: `r7-old-image-get.json`, `r7-candidate-restored-get.json`, `retained-session-mansion.json`, `release-state.json`, `r7-release-01.sync-candidate.log`, `r7-release-01.pipeline-candidate.log`, `checks/mansion-check-001.json`, `deployments/deployment-002.json`, `pipeline-candidate/result.json`. Known-good-phase files removed 2026-12-14.
- `mansion-only/r7-release-workflow-from-archive/r7-mansion-rollback/` (superseded, supplementary): `rollback-mansion.json`, `run.log`.
- `candidate-e82e4f2084df/`: `pipeline-result.json`, `pipeline.log`, `sync.log`, `deployment.json`, `check-005.json`, `mansion-check-005.json`.
