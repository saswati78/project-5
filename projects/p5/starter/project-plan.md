# P5 project plan

Written for: the facilitator and the learner(s) who must assign owners and sign off. Values that were not
supplied are marked **not supplied**. Nothing has been invented.

Team (synthetic IDs, e.g. `p5-team-a`, `learner-01`): **not supplied**. No learner names or IDs were given.
Starting source revision: `aed488b` (supplied W5.10 checkpoint, unmodified, first commit of `projects/p5/source`).
Known-good image (from a passing `result.json`): `localhost/academy-w5-api:known-good-6ec2de92c9ca`
(imageId `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5`, pipeline `pipeline-6ec2de92c9ca…/result.json`).
Alternative-game adapter available from the facilitator? [ ] yes [ ] no. **Not confirmed by a facilitator.** The reference integration was used, which is the supplied default.

## Agreed gaps (at most three)

| # | Criterion (observable) | Owner | Timebox | Evidence path | Failing/incomplete observation BEFORE (command + output) |
|---|---|---|---|---|---|
| 1 | After a win or loss: a completion message is shown, all four move controls are disabled, a move returns 409 `GAME_COMPLETE` with a requestId, and the stored state is unchanged | **UNASSIGNED** (learner to name) | **not recorded** | `evidence/final-20261211-0510/browser-completion.log`; `evidence/final-20261211-0510/http.log` | `run_browser_checks.py --scenario completion` on the supplied source → exit 1, `browser completion (3 of 8 failed)`: no completion message; `enabled: 4` move buttons after the win (`evidence/01-before-observations/browser-completion.log`) |
| 2 | After a browser refresh the last session is restored from the server. A session that no longer exists shows a clear `NOT_FOUND` message, the stale ID is forgotten, and New game still works | **UNASSIGNED** | **not recorded** | `evidence/final-20261211-0510/browser-reload.log`; `evidence/browser-reload-missing-0513/` | `run_browser_checks.py --scenario reload` on the supplied source → exit 1, `browser reload (3 of 3 failed)`: session ID and state not restored (`evidence/01-before-observations/browser-reload.log`) |
| 3 | A malformed, non-object or contract-violating hint reply gives 503 `HINT_UNAVAILABLE` (not 500 and not passed to the page), and the stored state is unchanged | **UNASSIGNED** | **not recorded** | `evidence/final-20261211-0510/hint.log` | `hint_failure_check.py` on the supplied source → exit 1, `hint failure checks (10/16)`: malformed and wrong-shape return 500 `INTERNAL_ERROR`; bad-envelope returns 200 (`evidence/01-before-observations/hint-failure-BEFORE-supplied-source.log`) |

At least one gap is a user-visible completion/error/reload improvement with a meaningful automated
acceptance test. Gaps 1 and 2 are user-visible. The automated acceptance test for gap 1 and its exact command,
with the expected failure before implementation:

```
W5_BROWSER_DIR="$W5_PACKAGE/browser" python3 projects/p5/checks/run_browser_checks.py \
  --source <supplied source copy> --workspace <new dir> --scenario completion
# Expected before the change: exit 1 ("browser completion (3 of 8 failed)": no completion message,
# 4 move buttons still enabled). Expected after the change: exit 0 ("PASS browser completion (8 checks)").
```

The owners of the three gaps were not named. The gaps were implemented in one session, so no milestone timing was
recorded. Any learner who takes over a gap must name themselves here before the classroom submission counts.

## Individual contributions

| Learner | Owned code/test/review contribution | Supplied code it builds on | Help received |
|---|---|---|---|
| **UNASSIGNED** | Not assigned. The implementation commits (`dff0c25`, `5b77dc5`, `486d86a`) were made in one session with an AI coding assistant and have no individual owner. | `Api/HintClient.cs`, `Api/Routes.cs`, `Api/wwwroot/*`, `Tests/Program.cs`, `Rules/*`, supplied `run.py`, `release.py`, `browser/rehearse.mjs` | AI coding assistant (drafting, debugging, test design, documentation). **Independent review: pending.** |

## Milestone log (540 minutes)

Times were not recorded. The work was done in one session, so the "Actual" column cannot show real minutes.
The "Output path" column shows what each milestone produced.

| Milestone | Planned end | Actual | Output path | Renegotiated? |
|---|---|---|---|---|
| Scope from rehearsal | Thu 30 | not recorded | `PROJECT-STATUS.md` §2 (three gaps, criteria) | No |
| Complete one user flow | Thu 120 | not recorded | `source/Tests/Program.cs` (P5 block), `checks/browser/p5-browser-checks.mjs` | No |
| Integrate and review | Thu 180 | not recorded. **Independent review pending** | `source/` commits `dff0c25`, `5b77dc5`, `486d86a` | No. Review is still open |
| Close remaining agreed gaps | Fri 90 | not recorded | `evidence/final-20261211-0510/` | No |
| Diagnose and rehearse recovery | Fri 150 | not recorded | `evidence/03-release/` (rollback to known-good, retained session `check-003`) | No |
| Release through prepared workflow | Fri 210 | not recorded | `evidence/03-release/`, release-02 pipelines and deployments | No |
| Handover and peer replay | Fri 270 | not recorded. **Peer replay pending** | `starter/handover.md` | No |
| Demonstrate individually | Fri 330 | **pending** (needs each learner) | none | Open |
| Repair blockers and reflect | Fri 360 | not recorded | `starter/evidence-index.md`, `reflection.md` | No |
