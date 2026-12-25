#!/usr/bin/env bash
# Run after any Gradle change: build files, settings, version catalog, gradle.properties,
# build-logic, or adding, removing or moving a module.
# Resolves and configures the project, then builds the debug app. Extra tasks may be passed.
# This does not refresh the IDE's project model or build iOS.
cd "$(dirname "$0")/../.." || exit 1
./gradlew assembleDebug --console=plain -q "$@"
status=$?
if [ $status -eq 0 ]; then echo "Gradle OK"; else echo "Gradle FAILED ($status)"; fi
exit $status
