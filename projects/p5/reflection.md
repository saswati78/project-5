# P5 reflection (implementation session draft)

Written for: each learner, who must replace this draft with their own reflection. This is an account of the
implementation session, not a personal reflection. It makes no claim about what any individual learner understands.

## What I did

- Inspected the supplied W5.10 checkpoint and the P5 brief. The checkpoint already connected the browser, the
  C# rules, SQLite, the hint adapter, telemetry, the container recipe and the release adapter.
- Chose three bounded gaps (completion, reload recovery, hint failure handling). Recorded failing observations on
  the unmodified source before any change.
- Changed the API hint adapter, the page, and the HTTP runner. Committed in three small commits.
- Ran the release workflow twice in fresh workspaces, with known-good first, candidate second, rollback, and return.
- Ran telemetry, the stop-and-restart check, and screenshots against the running service.

## What I got wrong and fixed

- **The completed-game API rule already existed.** I expected to build it. The real gap was the page and the missing
  test. The lesson: confirm what the code already does before writing a fix.
- **My first restart check failed on a harness bug.** `/health` returns plain text and my helper parsed JSON. The
  failing run also left an orphan process, which I stopped. Then my process cleanup used `pgrep -f` with a string
  that matched my own shell, which ended the command with exit 144. Lesson: match exact PIDs or paths, not
  substrings, when stopping processes.
- **The first release attempt pinned the migration init image to the candidate**, because the candidate was selected
  first. The supplied tool pins that image at the first selection. I kept the attempt as evidence and reran in a fresh
  workspace in the documented order. Lesson: read the tool's comments about one-time pins before running it.
- **A telemetry launch was misdirected.** My shell's working directory was wrong for the redirect, so the log went
  somewhere unexpected. The process itself was fine and its logs confirmed it. Lesson: use absolute paths for
  background redirects.

## What the evidence does and does not show

- It shows that the three gaps have automated checks that fail before and pass after, on the same machine, with
  the exact commands recorded.
- It shows a local Podman release, a rollback that kept the stored session readable, a Grafana record for the
  failed request, and a real stop/restart with the same database.
- It does **not** show a classroom deployment. Argo CD, the Git remote and the cluster were not available. The
  release is a labelled local reconcile.
- It does **not** show an independent review, human hint judgements, or individual demonstrations. Those need people.

## What I would do next

1. Get a second learner to review the three commits and record a decision with their own name.
2. Make the three human hint judgements against the hint text in `evidence/final-20261211-0510/rehearse-success.log`,
   separately from the runtime gates.
3. Name an owner and timebox for each gap, and write the owned contribution for each.
4. Add a browser scenario for a lost game (the API win and loss paths are already tested).
5. Repeat the release against the classroom GitOps remote when the facilitator supplies it.

## Individual section (each learner completes)

- What I changed and why:
- What I tested and what I expected to fail before my change:
- One request path I can explain from browser to SQLite:
- One thing I did not understand until I ran it:
- My next practice need:
