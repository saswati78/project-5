# Submission checklist: Haunted Mansion Mystery (5×5)

Written for: the learner completing the submission. Blank fields are for you to fill in. Nothing here has been filled in on your behalf.

## Identity and team (human; NOT VERIFIED)

- [ ] Team ID: ____________________
- [ ] Member names: ____________________
- [ ] Individual contributions (one line each): ____________________
- [ ] Owners and timeboxes: ____________________

## Reviews and judgements (human; NOT VERIFIED)

- [ ] Second-learner review: reviewer ____________ date ____________ outcome ____________
- [ ] Hint judgement 1 of 3: ____________________
- [ ] Hint judgement 2 of 3: ____________________
- [ ] Hint judgement 3 of 3: ____________________

## Demonstrations and handover (human; NOT VERIFIED)

- [ ] Individual demonstration: ____________________
- [ ] Peer replay of the handover: ____________________

## Facilitator items (NOT VERIFIED here)

- [ ] Facilitator approval of Haunted Mansion as an alternative game. The brief says an alternative game needs a facilitator-prepared adapter. **Not approved yet.**
- [ ] Classroom Argo CD path (`W5_GITOPS_REMOTE`): not run
- [ ] Classroom Git remote: not run
- [ ] Classroom Service: not verified

## Technical checks (done locally; see acceptance report)

- [x] Rules U1–U25: 25/25 (`evidence/mansion-only/rules-and-hint/`)
- [x] HTTP suite: 17/17 in each hint mode (`evidence/mansion-only/rehearsal-*/`)
- [x] Browser suite: 18/18 in each hint mode, headless Chromium only
- [x] Hint service contract: 25/25
- [x] Hint failure checks J4/J5: 39/39; J6: 13/13
- [x] Schema P4: 11/11; retired row: 10/10; restart R6: 16/16
- [x] Release pipeline, select, sync, check, stop in an isolated local workspace
- [ ] R5 telemetry in the release container (not verified; source-run only)
- [ ] R7 known-good rollback (NOT RUN; needs approval)

## Git and delivery

- [ ] Review the uncommitted changes on `haunted-mansion` (nothing committed or pushed yet)
- [ ] Confirm `main` is still at `eb484cc`
- [ ] Decide whether to commit and push (not done without your instruction)
- [ ] Confirm `assets/integrated-release/` is unchanged against the backup
- [ ] Decide whether to accept the new `410 BOARD_RETIRED` response (see `docs/API-CONTRACT-MANSION.md`)
