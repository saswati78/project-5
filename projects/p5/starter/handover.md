# Handover: academy game (Week 5 release)

Written for: a peer engineer who will run, test, release and recover this build without the original author.
Paths are relative to `projects/p5/`. Replace `$W5_PACKAGE` with the supplied package path
(`…/assets/integrated-release`). Do not copy credentials, kubeconfig or private environment records into this file.

## 1. Purpose and controls

The treasure hunt on the supplied 3×3 reference board. The player moves North, South, East or West, collects
the treasure (score 10), and reaches the exit. The winning sequence is East, East, South, South.

Controls in the browser page:

- **New game** creates a new session. It never deletes or replaces earlier sessions.
- **Session ID / Load session** loads any session by ID from the server.
- **North / West / East / South** send one move each. They are disabled after the game is won or lost.
- **Hint** asks the server for advice about the stored state. Advice never moves the player.
- **Fail next save** (needs `TRAINING_FAILURES=1`): forces a save failure to test atomicity.

Completion: when the game is won or lost, a banner says so and the move controls are disabled. The API also
rejects further moves with `409 GAME_COMPLETE`.

Reload: the browser remembers only the session ID (in `localStorage`). After a refresh the page loads that
session from the server. A session that no longer exists shows `NOT_FOUND` and the stale ID is forgotten.

## 2. Architecture

```
browser (wwwroot) --HTTP--> ASP.NET Core API --> C# rules (Rules/)
                                   |        \--> SQLite (GAME_DB, retained /data)
                                   \--> hint server (simulated model; reads stored state only)
```

- The browser sends an action (direction) only. The server loads the stored session, applies the rules, and
  saves the result in one transaction. A rejected action changes nothing.
- The hint route loads the stored session and forwards only that board and state to the hint server. Any
  client-supplied state is ignored. The API checks the hint reply against the envelope contract before the page
  sees it. A malformed reply or an illegal suggested move becomes `503 HINT_UNAVAILABLE`, with the state unchanged.
- Telemetry: each action gets a request ID and a span record (`game.action`) with status and outcome, sent to
  the collector, then to Loki. Grafana reads Loki.

Code map: `source/Api/` (routes, store, hint adapter, page), `source/Rules/` (rules), `source/Tests/` (HTTP
runner), `source/Rules.Tests/` (fixture tests), `source/hint-server/` (simulated model).

## 3. API examples

Representative responses from the running candidate (`curl`; full transcript in
`evidence/samples/deployed-candidate-api-samples.txt`).

```
POST /api/sessions  {"boardId":"reference"}                    -> 201 + envelope (state F01: position 0,0; 6 moves)
POST /api/sessions/{id}/actions {"type":"move","direction":"east"}
                                                               -> 200 {"sessionId":…,"state":{"position":{"x":1,"y":0},"movesRemaining":5,"score":0,"collected":[],"status":"playing"}}
POST …/actions {"type":"move","direction":"south"}  (wall)     -> 409 {"code":"ILLEGAL_ACTION","message":"Move rejected; confirmed state is unchanged.","requestId":"req-…"}
POST …/actions {"{"  (malformed)                                -> 400 {"code":"INVALID_REQUEST",…,"requestId":"req-…"}
POST …/actions after the win                                   -> 409 {"code":"GAME_COMPLETE",…,"requestId":"req-…"}
GET  /api/sessions/{id}                                        -> 200 envelope (equal to the last confirmed response)
POST /api/sessions/{id}/hint {}                                -> 200 {"hint":{"action":{"type":"move","direction":"east"},"explanation":"…"},"source":"model|fallback","requestId":"req-…"}
                                                               -> 200 {"hint":null,"source":"fallback","requestId":"req-…"} when no move is permitted
                                                               -> 503 {"code":"HINT_UNAVAILABLE",…} when the hint server is down or its reply is invalid
GET  /health                                                   -> 200 Healthy (header X-Lab-Release)
```

## 4. Startup and tests

From the package (replace with your path):

```bash
export W5_PACKAGE="$PWD/assets/integrated-release"     # one line
export W5_ATTEMPT="$(mktemp -d)"
cp -r projects/p5/source "$W5_ATTEMPT/source"            # or prepare.py 10 DEST for the supplied checkpoint
```

| Purpose | Command | Expected exit |
|---|---|---|
| Build, warnings as errors | `cd "$W5_ATTEMPT/source" && dotnet build Academy.slnx -c Release -warnaserror` | 0 |
| Rules unit tests (14) | `dotnet test Rules.Tests/Rules.Tests.csproj -c Release` | 0 |
| HTTP runner (53 checks) | `python3 "$W5_PACKAGE/run.py" test --source "$W5_ATTEMPT/source" --workspace "$W5_ATTEMPT/http"` | 0 |
| Hint failure matrix (16 checks) | `python3 projects/p5/checks/hint_failure_check.py --source "$W5_ATTEMPT/source" --workspace "$W5_ATTEMPT/hint"` | 0 |
| Browser scenarios (needs Playwright in `$W5_PACKAGE/browser`) | `W5_BROWSER_DIR="$W5_PACKAGE/browser" python3 projects/p5/checks/run_browser_checks.py --source "$W5_ATTEMPT/source" --workspace "$W5_ATTEMPT/b-<scenario>" --scenario completion\|reload\|reload-missing\|hint-unavailable\|layout` | 0 each |
| Supplied rehearsal (includes browser and restart) | `python3 "$W5_PACKAGE/run.py" rehearse --source "$W5_ATTEMPT/source" --workspace "$W5_ATTEMPT/r-<mode>" --hint-mode success\|validation\|timeout` | 0 each |
| Stop and restart, same database | `python3 projects/p5/checks/restart_check.py --source "$W5_ATTEMPT/source" --workspace "$W5_ATTEMPT/restart" --port 5072` | 0 |
| Serve, keep the database | `python3 "$W5_PACKAGE/run.py" serve --source "$W5_ATTEMPT/source" --workspace "$W5_ATTEMPT/serve" --hint-mode success --port 5055` | runs until Ctrl+C |

Every command above needs a **new** workspace directory (except `serve`, which reuses its own).

## 5. Simulated hint modes and limitations

The "model" is deterministic, selected by `HINT_MODE`. No live provider, key or network call is made.

| Mode | What happens | Page source |
|---|---|---|
| `success` | Simulated model suggests a permitted move; the server validates it | `model` |
| `validation` | Simulated model suggests an impossible move; validation fails; fallback is the first permitted direction in N, E, S, W order | `fallback` |
| `timeout` | Simulated model answers after the 400 ms deadline; fallback as above | `fallback` |
| (hint server stopped) | The API gets a connection error and returns `503 HINT_UNAVAILABLE` | error message, state unchanged |

Limitations:
- The hint text is a simulation. Whether a hint is useful is a human judgement. Three judgements are **pending**
  (not made here). Runtime gates above are separate evidence.
- The deployed Service in the local release runs `HINT_MODE=timeout` (supplied GitOps template).

## 6. Identities

| Item | Value (this release) |
|---|---|
| Working-copy source commit (final) | `486d86a` (supplied checkpoint `aed488b`; hint contract `dff0c25`; page and tests `5b77dc5`) |
| Known-good source commit | `6ec2de92c9ca243aca30cc764a2cf44a2669748e` |
| Known-good image tag and ID | `localhost/academy-w5-api:known-good-6ec2de92c9ca`; `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5` |
| Candidate source commit (release copy) | `5c62ad2ad5107a6a586f73aa0058b647a9075198` (content identical to `486d86a`) |
| Candidate image tag and ID | `localhost/academy-w5-api:p5-candidate-5c62ad2ad510`; `650af900261d4ae0fc04aacb55cd2dc60238e41c39d29f3f0f6a188e17f447f2` |
| Configuration commit (final, selects candidate) | `49814b6e22a6ec5eb57fec3b561b0ba1e4ec641c` |
| Runtime image ID (final) | `650af900261d4ae0fc04aacb55cd2dc60238e41c39d29f3f0f6a188e17f447f2` (equals the pipeline imageId) |
| Migration init image (pinned at first selection) | `localhost/academy-w5-api:known-good-6ec2de92c9ca` |

Identities are read from `release-state.json`, `pipeline-*/result.json` and the `deployments/` records.

## 7. Retained directory and reset semantics

- Each release workspace keeps its storage in a Podman volume named `academy-w5-rel-<hash>-data` (local reconcile).
  Classroom templates use a host path `/var/lib/academy-w5/data` (retained, single node). `release.py stop` and
  `sync` never remove it.
- Local `serve` keeps `<workspace>/data/game.db`. Repeating the same command reloads the same sessions.
- **New game** creates a new session in the same database. Earlier sessions are untouched. This is the way to
  start a fresh game.
- **Deleting storage** (the database file or the volume) destroys every session. Do not do this to reset a game.
  Nothing in this release does it.

## 8. Migration assumptions

- Schema: one migration, `InitialSessions`. The API applies it only when run with `--migrate` (an explicit step;
  the container's init container and `run.py` both do this). The server does not migrate on normal start.
- An image restore does **not** roll back data. Restoring the known-good image keeps the database as it is. The
  candidate in this release has no schema change, so both images read the same data. Verified in both directions:
  in release-02 the session created by the known-good image was read unchanged by the candidate and again after
  the rollback (`checks/check-002.json`, `check-003.json`); in the superseded release-01 a session created by the
  candidate was read unchanged by the known-good image after the rollback (`checks/check-002.json` there).
- The migration init image is pinned at the **first** `select`. Select the known-good image first when you need
  the known-good migration (see `release-02` steps and the superseded `release-01`).

## 9. Restore commands

Restore the known-good image without touching storage (local reconcile):

```bash
R="$P5/work/release-02"                       # your release workspace
python3 "$W5_PACKAGE/release.py" select --workspace "$R" --image localhost/academy-w5-api:known-good-6ec2de92c9ca
python3 "$W5_PACKAGE/release.py" sync   --workspace "$R"    # reconcile, then check
python3 "$W5_PACKAGE/release.py" check  --workspace "$R"    # functional check incl. the retained session
```

Return to the candidate with the same three commands and `--image localhost/academy-w5-api:p5-candidate-5c62ad2ad510`.
If `sync` reports not ready: keep the logs, select the known-good image and sync again. Do not delete storage.

Classroom Argo CD sync is **not used here**. It needs `W5_GITOPS_REMOTE`, `W5_ARGOCD_APP` and `W5_SERVICE_URL`,
which are facilitator-supplied and were not available.

## 10. Request-ID diagnosis

1. A browser error shows the code and the request ID, for example `ILLEGAL_ACTION … (request req-…)`.
2. Find the request in the API log (JSON, one object per line). The `game.action` record has `requestId`, `status`,
   `outcome` (`accepted` or `rejected`), `traceId`, `durationMs`:
   For `run.py` workspaces: `grep req-… <workspace>/api.log`. For the release Podman runtime, the API writes to
   its container: `podman logs academy-w5-rel-<hash>-api | grep req-…` (the container name is in
   `<release-workspace>/release-state.json` as `name`, plus `-api`).
3. For the Grafana view, open the "Hint request evidence" dashboard and type the request ID in the **Request ID**
   box (last 15 minutes). The telemetry check queries Loki with `{job="academy-w5-actions"} |= "<request id>"` through
   the Grafana data source.
4. Confirm the stored state: `GET /api/sessions/{id}` must equal the last confirmed envelope. A rejected action
   changes nothing, so the state should match the position before the request.

Worked example (evidence in `evidence/05-telemetry/`): request `req-0c1b4ee670ad`, the injected save failure.
The API log and Grafana show status 500, outcome `rejected`, span status `Error`. The stored state is still
`x=1, y=0`.

## 11. Limitations and follow-up owners

| # | Limitation | Follow-up owner |
|---|---|---|
| 1 | No classroom Argo CD, Git remote or Kubernetes: the release is a **local Podman reconcile**, labelled as such. The Service URL is `127.0.0.1` and will not survive a reboot | UNASSIGNED (facilitator to supply the classroom GitOps path) |
| 2 | Independent review by a second learner: **pending**. No reviewer decision recorded | UNASSIGNED (second learner) |
| 3 | Three human hint-usefulness judgements: **pending** | UNASSIGNED (learner or facilitator) |
| 4 | Owners of the three gaps and the individual contribution table are not assigned; no names were supplied | UNASSIGNED (team) |
| 5 | Browser checks use Chromium only | UNASSIGNED |
| 6 | Hint is simulated. No live model was used | n/a (supplied design) |
| 7 | Telemetry used a local Loki and Grafana pod, not the classroom instance | UNASSIGNED (facilitator) |
| 8 | Missing-session recovery and the completed lost-game browser path are tested through the API (win/loss) and the browser (missing session). A browser lost-game run is not automated | UNASSIGNED |
| 9 | The Playwright install was placed in the supplied `browser/node_modules` (gitignored) per the facilitator setup | n/a |
| 10 | Other sessions' processes and Podman pods were present on the machine and were not touched | n/a |
