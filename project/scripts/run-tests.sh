#!/usr/bin/env bash
# All local checks: code style, Android Lint, code smells, host unit tests, architecture rules, common and iOS Kotlin compilation.
# This does not run device or iOS tests, or link and build the iOS app (needs a Mac).
cd "$(dirname "$0")/../.." || exit 1
tasks="ktlintCheck detekt :androidApp:lintDebug testAndroidHostTest compileCommonMainKotlinMetadata compileKotlinIosSimulatorArm64"
[ -d architectureTest ] && tasks="$tasks :architectureTest:test"
./gradlew $tasks --continue --console=plain -q "$@"
status=$?
if [ $status -eq 0 ]; then echo "Tests OK"; else echo "Tests FAILED ($status)"; fi
exit $status
