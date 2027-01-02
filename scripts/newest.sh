#!/usr/bin/env bash
# Say if this run has the newest commit of main. A run with an older commit must not put its site over a newer one.
# usage in a workflow: scripts/newest.sh, with GH_TOKEN. It writes `newest=true` or `newest=false` to the outputs of the step.
set -euo pipefail

main=$(gh api "repos/$GITHUB_REPOSITORY/commits/main" --jq .sha)
if [ "$main" = "$GITHUB_SHA" ]; then
  echo "newest=true" >>"$GITHUB_OUTPUT"
else
  echo "newest=false" >>"$GITHUB_OUTPUT"
  echo "::notice::main has the newer commit $main, so this run puts nothing online. The run of that commit does it."
fi
