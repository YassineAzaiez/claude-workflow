#!/usr/bin/env bash
# Claude Code Stop hook (.claude/settings.json): when the workflow or its skills changed, saves them
# to the PRIVATE repository. It never publishes; that stays a decision of the user.
#
# It never blocks the session: a failure is shown as a message, and the next turn tries again.
set -uo pipefail

SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/backup-workflow.sh"
LOG="${TMPDIR:-/tmp}/autosave-workflow.log"
LOCK="${TMPDIR:-/tmp}/autosave-workflow.lock"
export GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never  # fail instead of waiting for a password

say() { printf '{"systemMessage": "%s"}\n' "$(printf '%s' "$1" | tr '\\"\n\r\t' "/'   ")"; }

bash "$SCRIPT" --check >"$LOG" 2>&1 && exit 0

# Two sessions can stop at the same moment. A lock older than 10 minutes was left by a killed run.
find "$LOCK" -maxdepth 0 -mmin +10 -exec rmdir {} \; 2>/dev/null
mkdir "$LOCK" 2>/dev/null || exit 0
trap 'rmdir "$LOCK"' EXIT

if bash "$SCRIPT" "chore: automatic save of workflow changes" >"$LOG" 2>&1; then
  say "Workflow changes saved to the private repository."
else
  say "Workflow changes were NOT saved: $(grep -m 1 -E '^(error|fatal|remote):' "$LOG" || tail -n 1 "$LOG") (details: $LOG)"
fi
exit 0
