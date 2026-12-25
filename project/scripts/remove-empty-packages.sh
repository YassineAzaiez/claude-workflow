#!/usr/bin/env bash
# Delete empty packages inside source sets. Source set folders and their
# kotlin/ roots are kept.
cd "$(dirname "$0")/../.." || exit 1
find androidApp shared core feature -depth -type d -empty -path '*/src/*/kotlin/*' -not -path '*/build/*' -print -delete
