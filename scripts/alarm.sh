#!/usr/bin/env bash
# A run on main failed, so the site online can be old. Open an issue, or write a comment on the issue that is open.
# The refresh runs each hour, so a comment comes at most one time in 20 hours. usage in a workflow: scripts/alarm.sh, with GH_TOKEN.
set -euo pipefail

title="The site online can be old"
text="The workflow $GITHUB_WORKFLOW failed on main, so the newest change, books or lessons can be missing on the site: $GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"

found=$(gh issue list --repo "$GITHUB_REPOSITORY" --state open --label kind/ci --limit 100 --json number,title,updatedAt \
  --jq "[.[] | select(.title == \"$title\")][0] // empty | \"\(.number) \((now - (.updatedAt | fromdate)) / 3600 | floor)\"")
read -r number hours <<<"$found" || true
if [ -z "$found" ]; then
  gh issue create --repo "$GITHUB_REPOSITORY" --title "$title" --label kind/ci --label kind/site \
    --body "$text"$'\n\n'"Close this issue when a later run on main is good."
elif [ "$hours" -ge 20 ]; then
  gh issue comment "$number" --repo "$GITHUB_REPOSITORY" --body "$text"
else
  echo "the issue $number is open and has a word of the last 20 hours"
fi
