#!/usr/bin/env bash
# Saves the workflow, the project skills and the personal skills it uses to GitHub.
#
#   bash .claude/scripts/backup-workflow.sh "what changed"             private repository only
#   bash .claude/scripts/backup-workflow.sh --publish "what changed"   private, then the PUBLIC one
#   bash .claude/scripts/backup-workflow.sh --check                    is anything unsaved? (exit 1: yes)
#
# autosave-workflow.sh, a Claude Code Stop hook, runs the first form by itself after each change.
# The private repository gets everything. Publish only when the user says it is ready: the public
# repository leaves out PRIVATE_FILES and serves the guide's website (GitHub Pages, from docs/).
#
# The repositories are separate folders on purpose: a git repository inside .claude/ would make
# wf.py take .claude/ for the project root.
set -euo pipefail

PUBLISH=false
CHECK=false
case "${1:-}" in
  --publish) PUBLISH=true; shift ;;
  --check) CHECK=true; shift ;;
esac
case "${1:-}" in -*) echo "error: unknown option $1" >&2; exit 1 ;; esac
MESSAGE="${1:-chore: back up the workflow and skills}"

PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PRIVATE="${WORKFLOW_PRIVATE_DIR:-$(dirname "$PROJECT")/claude-workflow-private}"
PUBLIC="${WORKFLOW_PUBLIC_DIR:-$(dirname "$PROJECT")/claude-workflow}"
PERSONAL="$HOME/.claude/skills"
# The personal skills run-workflow reads or calls. Add one here when a step starts using it.
PERSONAL_SKILLS=(to-spec to-tickets grilling tdd pr)
# Paths under .claude/ that must never be public.
PRIVATE_FILES=(workflow/docs/roadmap-verification-and-workflow.md workflow/runs settings.json)
SECRETS='gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'

fail() { echo "error: $1" >&2; exit 1; }

require_repo() {  # only ever clear folders inside a repository this script knows
  [ -d "$1/.git" ] && [ -f "$1/.workflow-backup" ] || fail "$1 is not a backup repository; clone it there first"
  case "$(git -C "$1" config user.email || true)" in
    *@users.noreply.github.com) ;;
    *) fail "set a GitHub no-reply user.email in $1, so commits do not show a real address" ;;
  esac
}

copy_files() {
  rm -rf project personal-skills
  mkdir -p project personal-skills
  cp -r "$PROJECT/.claude/scripts" "$PROJECT/.claude/skills" "$PROJECT/.claude/workflow" \
    "$PROJECT/.claude/settings.json" project/
  for name in "${PERSONAL_SKILLS[@]}"; do cp -r "$PERSONAL/$name" "personal-skills/$name"; done
  find project personal-skills -name __pycache__ -type d -prune -exec rm -rf {} +
}

is_saved() {  # same files, everything committed, everything pushed
  local name
  for name in scripts skills workflow settings.json; do
    diff -rq -x __pycache__ -x runs "$PROJECT/.claude/$name" "$PRIVATE/project/$name" || return 1
  done
  for name in "${PERSONAL_SKILLS[@]}"; do
    diff -rq -x __pycache__ "$PERSONAL/$name" "$PRIVATE/personal-skills/$name" || return 1
  done
  [ -z "$(git -C "$PRIVATE" status --porcelain)" ] || { echo "uncommitted files in $PRIVATE"; return 1; }
  [ -z "$(git -C "$PRIVATE" log --oneline '@{upstream}..HEAD')" ] || { echo "unpushed commits in $PRIVATE"; return 1; }
}

commit_and_push() {
  if grep -rlIE --exclude-dir=.git -e "$SECRETS" .; then
    fail "the files above look like they hold a secret; nothing was committed"
  fi
  git add -A
  if git diff --cached --quiet; then
    echo "  nothing changed"
  else
    git commit -q -m "$MESSAGE"
    git --no-pager show --stat --format= HEAD | sed 's/^/ /'
  fi
  git push -q -u origin HEAD
}

require_repo "$PRIVATE"
if $CHECK; then
  if is_saved; then echo "saved"; exit 0; else exit 1; fi
fi
if $PUBLISH; then require_repo "$PUBLIC"; fi
for file in "${PRIVATE_FILES[@]}"; do
  [ -e "$PROJECT/.claude/$file" ] || fail "private file $file is missing or was renamed; fix PRIVATE_FILES"
done

echo "private: $PRIVATE"
cd "$PRIVATE"
copy_files
commit_and_push

if ! $PUBLISH; then
  echo "the public repository was not touched; use --publish when it is ready"
  exit 0
fi

echo "PUBLIC: $PUBLIC"
cd "$PUBLIC"
copy_files
for file in "${PRIVATE_FILES[@]}"; do rm -r "project/$file"; done
mkdir -p docs
cp "$PROJECT/.claude/workflow/docs/workflow-guide.html" docs/index.html
touch docs/.nojekyll
commit_and_push
