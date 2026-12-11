#!/usr/bin/env bash
# P5 final verification on the committed source. Every step writes its log to $OUT and records its exit code.
#   bash final_verification.sh <OUT_DIR> <STEP>      STEP: build | rules | http | hint | browser | rehearse | all
# Each run uses NEW workspaces under OUT_DIR so earlier evidence is never overwritten.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
P5="$(dirname "$HERE")"
SRC="$P5/source"
PACKAGE="/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/assets/integrated-release"
OUT="$1"; STEP="$2"
mkdir -p "$OUT"
rec() { echo "$1 exit=$2" | tee -a "$OUT/exit-codes.txt"; }

if [[ "$STEP" == build || "$STEP" == all ]]; then
  (cd "$SRC" && dotnet build Academy.slnx -c Release -warnaserror) > "$OUT/build-warnaserror.log" 2>&1; rec "dotnet build -warnaserror" $?
fi
if [[ "$STEP" == rules || "$STEP" == all ]]; then
  (cd "$SRC" && dotnet test Rules.Tests/Rules.Tests.csproj -c Release) > "$OUT/rules-tests.log" 2>&1; rec "dotnet test Rules.Tests" $?
fi
if [[ "$STEP" == http || "$STEP" == all ]]; then
  python3 "$PACKAGE/run.py" test --source "$SRC" --workspace "$OUT/http" > "$OUT/http.log" 2>&1; rec "run.py test" $?
fi
if [[ "$STEP" == hint || "$STEP" == all ]]; then
  python3 "$HERE/hint_failure_check.py" --source "$SRC" --workspace "$OUT/hint" > "$OUT/hint.log" 2>&1; rec "hint_failure_check.py" $?
fi
if [[ "$STEP" == browser || "$STEP" == all ]]; then
  for s in completion reload reload-missing hint-unavailable layout; do
    python3 "$HERE/run_browser_checks.py" --source "$SRC" --workspace "$OUT/browser-$s" --scenario "$s" > "$OUT/browser-$s.log" 2>&1
    rec "browser $s" $?
  done
fi
if [[ "$STEP" == rehearse || "$STEP" == all ]]; then
  for m in success validation timeout; do
    python3 "$PACKAGE/run.py" rehearse --source "$SRC" --workspace "$OUT/rehearse-$m" --hint-mode "$m" > "$OUT/rehearse-$m.log" 2>&1
    rec "run.py rehearse --hint-mode $m" $?
  done
fi
echo "done step $STEP"
