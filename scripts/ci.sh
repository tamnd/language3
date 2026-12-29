#!/usr/bin/env bash
# All checks of this repository. The workflow ci.yml runs this script. Run it before you open a pull request.
# The checks that do not need each other run at the same time. Each one has its own log, and all of them run to the end.
set -euo pipefail
cd "$(dirname "$0")/.."

logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
names=() jobs=()

start() { # start NAME COMMAND...: run one check in the background
  local name=$1
  shift
  "$@" >"$logs/$name" 2>&1 &
  names+=("$name") jobs+=("$!")
}

finish() { # wait for each check, and print its log
  local i bad=0
  for i in "${!jobs[@]}"; do
    if wait "${jobs[$i]}"; then echo "ci: ${names[$i]}: good"; else echo "ci: ${names[$i]}: FAILED" && bad=1; fi
    sed 's/^/  /' "$logs/${names[$i]}"
  done
  names=() jobs=()
  return "$bad"
}

start changes python3 scripts/changes.py check ${CHANGES_BASE:+--base "$CHANGES_BASE"}
start style python3 scripts/style.py
start build python3 site/build.py
start tools npm ci --ignore-scripts --no-audit --no-fund
finish

start links python3 scripts/links.py
start html node_modules/.bin/html-validate 'build/**/*.html'
start pages node scripts/pages.mjs
finish
echo "ci: all checks passed"
