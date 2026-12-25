#!/usr/bin/env bash
# Replace composeApp references with the shared module in project skills.
cd "$(dirname "$0")/../.." || exit 1
grep -rlE 'composeApp|ComposeApp' .claude/skills | while read -r f; do
  sed -i -e 's/or "composeApp"/or "shared module"/' \
         -e 's/:composeApp/:shared/g' \
         -e 's/"ComposeApp"/"Shared"/g' \
         -e 's/^import ComposeApp\(\r\?\)$/import Shared\1/' "$f"
  echo "updated $f"
done
grep -rnE 'composeApp|ComposeApp' .claude/skills || echo "No composeApp references left."
