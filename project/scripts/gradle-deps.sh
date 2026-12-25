#!/usr/bin/env bash
# Check that a build refactor did not change what the Android app depends on.
# Usage: gradle-deps.sh save      (before the change)
#        gradle-deps.sh compare   (after the change)
cd "$(dirname "$0")/../.." || exit 1
saved=build/deps-snapshot.txt

# Unique dependencies without the tree drawing, so reordering is not reported.
list() {
  local out
  out=$(./gradlew :androidApp:dependencies --configuration debugRuntimeClasspath --console=plain -q) || return 1
  printf '%s\n' "$out" | sed -nE 's/^[| ]*[+\\]--- //p' | sed -E 's/ \([*cn]\)$//' | sort -u
}

case "$1" in
  save)
    mkdir -p build
    list > "$saved" || exit 1
    echo "Saved $(wc -l < "$saved") entries to $saved" ;;
  compare)
    [ -f "$saved" ] || { echo "Run '$0 save' first."; exit 2; }
    current=$(list) || exit 1
    if diff "$saved" <(printf '%s\n' "$current"); then echo "Dependencies unchanged"; else exit 1; fi ;;
  *)
    echo "Usage: $0 save|compare"; exit 2 ;;
esac
