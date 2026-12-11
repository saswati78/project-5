# R3: known-good image provenance

Written for: the project owner and the facilitator reviewing the P5 submission.
Status: **PARTIAL**. The source content is verified. The recorded commit is not in this repository.

## What the records say

| Record | Value | File |
|---|---|---|
| Release init, known-good source | commit `6ec2de92c9ca243aca30cc764a2cf44a2669748e` | `release-init.log` |
| Known-good pipeline | `passed: true`, image `localhost/academy-w5-api:known-good-6ec2de92c9ca`, image ID `ab663964d0d588cc52db0b656a3c77235c326733d37f676215d8f133e751d5b5` | `pipeline-known-good-result.json`, `pipeline-known-good-image.log` |
| Image label | `org.opencontainers.image.revision=6ec2de92c9ca243aca30cc764a2cf44a2669748e` (read from the local image with `podman image inspect`, read-only) | `known-good-image-labels.txt` |
| Deployment on the known-good release | `selectedImage` and `runtimeImageId` match the image above | `deployment-001.json` |

## What I verified

1. **Content of the recorded commit.** The release workspace keeps its own git repository,
   `work/release-02/source`. That repository contains commit `6ec2de92` (subject "Known-good integrated checkpoint").
   Its tree hash is `2a8b82e0ebdd62f38cd6b51d7ca14b159e92fad3`. The archive of that commit is saved as
   `known-good-source-6ec2de92.tar` (SHA-256 in `known-good-source-6ec2de92.tar.sha256`).
2. **Match with `main`.** The same tree hash is the tree of commit `aed488b6c79e5b35e55ed50286d56ee4854bd179` on
   `main`. That commit is "Supplied W5.10 complete integrated checkpoint (starting revision)". Extracting the
   archive and comparing it with `git archive aed488b` gave no differences (`diff -r` identical, 50 files).
3. **The image came from that source.** The image label names commit `6ec2de92`, and the pipeline record ties the
   image to that commit.

## What I could not verify

- **Commit `6ec2de92` is not in this repository** (`git cat-file -t 6ec2de92…` fails in `projects/p5/source`).
  So the commit cannot be checked against `main`'s history.
- The two commits have the same content but different commit metadata (author, date, and parent). The metadata is
  not copied into this folder. A commit with the same tree but other metadata is a different commit object, so the
  hash in the records is not a `main` commit.
- No other copy of `6ec2de92` was found. I checked this repository (`cat-file` and the branch reflog) and the
  release workspace repositories under `work/`. This repository has no git remote configured, and I did not search
  other machines. The only copy found is the release workspace's repository.

## Commands used (read-only except for the archive file written in this folder)

```
git -C WORK/release-02/source rev-parse 6ec2de92c9ca243aca30cc764a2cf44a2669748e^{tree}
git -C projects/p5/source rev-list main          # for each commit: rev-parse <commit>^{tree}, compare
git -C WORK/release-02/source archive --format=tar -o known-good-source-6ec2de92.tar 6ec2de92c9ca243aca30cc764a2cf44a2669748e
sha256sum known-good-source-6ec2de92.tar
mkdir DIR && tar -x -f known-good-source-6ec2de92.tar -C DIR
git -C projects/p5/source archive aed488b6c79e5b35e55ed50286d56ee4854bd179 | tar -x -C DIR2
diff -r DIR DIR2                                  # no output: identical
podman image inspect localhost/academy-w5-api:known-good-6ec2de92c9ca --format '{{.Id}} {{index .Labels "org.opencontainers.image.revision"}}'
```

## Decision needed

Accept the content match (tree `2a8b82e0…` on `aed488b`) as the known-good provenance for this submission, or create
a new known-good record that names `aed488b`. The second option needs a new pipeline run and a rebuilt image, so it
needs your approval first. I have not changed the known-good image or its record.
