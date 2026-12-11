# P5 project status report (Phase 1 inspection, then phases 2–8 outcome)

Written for: the learner(s) and facilitator who will review this P5 submission.

Working copy: [source/](source/) (git repository, 4 commits, clean). Starting revision `aed488b` is the
supplied W5.10 checkpoint, unmodified. Evidence is under [evidence/](evidence/).

## 1. Starter status

| Area | Supplied state | Verified by |
|---|---|---|
| C# rules engine (3×3 treasure board, F01–F11 fixtures) | Complete. 14/14 xUnit rules tests pass. | `dotnet test Rules.Tests` |
| ASP.NET Core API: create, get, action, hint, health | Complete. Explicit `--migrate`, SQLite storage with transactional save. | `run.py test` (HTTP runner) |
| Rejected actions (wall, malformed, unknown direction, after-write failure) | Complete with 400/409/500 and `requestId`. | HTTP runner |
| Completed-game API rejection (`GAME_COMPLETE`) | Already correct in the rules engine. Not covered by any supplied test. | Added test (see §4, gap 1) |
| Hint path (`/api/sessions/{id}/hint`) | Server-authoritative, forged client state ignored. Stopped hint server gives 503 `HINT_UNAVAILABLE`. | `rehearse` and browser check |
| Hint server replies that are malformed or violate the envelope | **Not handled**: 500 `INTERNAL_ERROR` (malformed/array) or passed through to the page (bad direction). | Observation, see §3 |
| Browser page | Plays the game, shows state and rejected-action errors. No completion message, move buttons stay enabled after the game ends. Refresh loses the session. | Observation, see §3 |
| Browser checker (Playwright, Chromium) | Complete. Passes `rehearse` in all three hint modes. | `run.py rehearse` |
| Container recipe, classroom GitOps templates, release/recovery adapter | Complete for the local adapter. Argo CD, Kubernetes cluster and Git remote are facilitator-supplied and **not available here**. | `release.py` |
| Telemetry (action spans, collector, Loki, Grafana) | Complete. Grafana data-source query works with own pod. | `run.py telemetry` |

## 2. Missing functionality and required gaps (at most three, as the brief allows)

| # | Gap | Criterion (observable) | Status |
|---|---|---|---|
| 1 | Completed game | After a win or loss: a completion message is shown, all four move controls are disabled, a move request returns 409 `GAME_COMPLETE` with a `requestId`, and the stored state is unchanged. | Done |
| 2 | Reload recovery | After a browser refresh the last session is restored from the server. A session that no longer exists shows a clear `NOT_FOUND` message, the stale ID is forgotten, and New game still works. | Done |
| 3 | Hint failure handling | A malformed, non-object, or contract-violating hint reply returns 503 `HINT_UNAVAILABLE`, not 500, and the stored state is unchanged. | Done |

Owners and timeboxes for these gaps are **not assigned**: no learner names were supplied, so no owner
has been invented. A learner must name the owner of each gap before this can be treated as a
classroom submission. See [starter/project-plan.md](starter/project-plan.md).

Out of scope (not implemented, not needed): authentication, multiplayer, new database, new game
board, live model, classroom deployment platform. A responsive CSS rule was added as part of gap 1;
it was not a failing observation (the baseline already fitted a 360px screen), so it is recorded as a
regression guard only.

## 3. Failing or incomplete observations before implementation

All observations were captured on the unmodified supplied source (`attempt-01-baseline/project`,
copied to `source/` before changes).

| Observation | Result before | Log |
|---|---|---|
| Hint failure matrix (16 checks) | 10/16. Malformed JSON and a JSON array return 500 `INTERNAL_ERROR`. A bad direction (`up`) is returned to the page as a 200 advice. | [evidence/01-before-observations/hint-failure-BEFORE-supplied-source.log](evidence/01-before-observations/hint-failure-BEFORE-supplied-source.log) |
| Browser completion (8 checks) | 5/8. No completion message; all four move buttons enabled after the win. The 409 `GAME_COMPLETE` on the API already worked. | [evidence/01-before-observations/browser-completion.log](evidence/01-before-observations/browser-completion.log) |
| Browser reload (3 checks) | 0/3. Refresh loses the session ID and state. | [evidence/01-before-observations/browser-reload.log](evidence/01-before-observations/browser-reload.log) |
| Browser hint unavailable (5 checks) | 5/5. Already correct (stopped hint server shows a clear message and state is unchanged). Not changed. | [evidence/01-before-observations/browser-hint-unavailable.log](evidence/01-before-observations/browser-hint-unavailable.log) |
| Browser narrow layout (3 checks) | 3/3. Already fitted a 360px screen. Guard only. | [evidence/01-before-observations/browser-layout.log](evidence/01-before-observations/browser-layout.log) |

## 4. Changes made (source commits)

| Commit | Change |
|---|---|
| `dff0c25` | `Api/HintClient.cs`: a malformed, non-object or contract-violating hint reply is treated as unavailable (503). The envelope check requires `source` of `model` or `fallback`, `hint` null or a move with a direction legal from the stored state, and a 1–160 character explanation. |
| `5b77dc5` | Page (`app.js`, `index.html`, `styles.css`) and HTTP runner (`Tests/Program.cs`): completion banner, move controls disabled after the game ends (applied on every UI state change), session ID remembered in `localStorage` and restored from the server, small-screen layout. HTTP tests for the win and loss sequences and the 409 `GAME_COMPLETE` rejection. |
| `486d86a` | `Api/Program.cs`: release label `p5-candidate` so the running release identifies itself in `X-Lab-Release`. |

The browser-stored value is only the session ID. Game state always comes from `GET /api/sessions/{id}`.

## 5. Tests

Owned tests (run from [checks/](checks/)):

- [checks/hint_failure_check.py](checks/hint_failure_check.py): 16 checks, real API process, four hint backends.
- [checks/run_browser_checks.py](checks/run_browser_checks.py) with [checks/browser/p5-browser-checks.mjs](checks/browser/p5-browser-checks.mjs): completion, reload, reload-missing, hint-unavailable, layout.
- Added to the supplied runner: [source/Tests/Program.cs](source/Tests/Program.cs) (P5-owned block, win and loss).

Supplied tests run unchanged: rules xUnit (14), `run.py test` (HTTP), `run.py rehearse` in
`success`, `validation`, `timeout` modes (each includes the browser checker and the restart check).

Final results on the committed HEAD are in §6 and in [evidence/final-20261211-0510/exit-codes.txt](evidence/final-20261211-0510/exit-codes.txt).

## 6. Release and recovery (local only)

Two release attempts are kept:

- `work/release-01` (superseded): the candidate was selected first, so the migration init image was pinned to the candidate. Kept as evidence, not used as the final result. Logs: [evidence/03-release/superseded-release-01-logs/](evidence/03-release/superseded-release-01-logs/).
- `work/release-02` (final): known-good first, then candidate, rollback to known-good, return to candidate. All sync steps: PASS. Records: [evidence/03-release/](evidence/03-release/).

Deploy mode is **LOCAL RECONCILE on Podman**, not Argo CD. The classroom Git remote, Argo CD and Kubernetes
were not configured (`W5_GITOPS_REMOTE`, `W5_ARGOCD_APP`, `W5_SERVICE_URL` unset). The release tool
labels this clearly. Nothing here is a classroom deployment.

Identities (release-02):

| Item | Value |
|---|---|
| Known-good source commit | `6ec2de92c9ca243aca30cc764a2cf44a2669748e` |
| Known-good image / ID | `localhost/academy-w5-api:known-good-6ec2de92c9ca` / `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5` |
| Candidate source commit (release copy) | `5c62ad2ad5107a6a586f73aa0058b647a9075198` (content identical to working copy HEAD `486d86a`) |
| Candidate image / ID | `localhost/academy-w5-api:p5-candidate-5c62ad2ad510` / `650af900261d4ae0fc04aacb55cd2dc60238e41c39d29f3f0f6a188e17f447f2` |
| Final configuration revision | `49814b6e22a6ec5eb57fec3b561b0ba1e4ec641c` (selects the candidate) |
| Final Service | `http://127.0.0.1:39521`, `X-Lab-Release: p5-candidate`, still running |

## 7. Telemetry

A failed action (injected after-write failure) was correlated end to end: request
`req-0c1b4ee670ad`, status 500, outcome `rejected`, trace ID present, stored state unchanged. It reached
the Grafana data source through the supplied Loki pod. See [evidence/05-telemetry/](evidence/05-telemetry/)
and [evidence/grafana/](evidence/grafana/).

## 8. Restart

A real stop-and-restart with `run.py serve` on the same workspace: every field matches before and after
(session ID, board, position, moves remaining, score, collected, status), the New game does not change the
original session, and the database holds both. See [evidence/04-restart/](evidence/04-restart/).

## 9. Items that need a person (not done by me)

- Independent review by a second learner: **pending**. No review decision recorded.
- Three human hint-usefulness judgements: **pending**. Runtime gates are recorded separately.
- Individual demonstration and each learner's owned code/test/review explanation: **pending**.
- Named owners for gaps, the team ID, and the individual contributions table: **pending**.
- Classroom Argo CD / Git remote / Service: **unavailable** in this environment.
