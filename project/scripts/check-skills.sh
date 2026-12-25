#!/usr/bin/env bash
# List references in project skills that may not match this codebase.
# Usage: check-skills.sh [extended-regex]
cd "$(dirname "$0")/../.." || exit 1
pattern="${1:-:composeApp|import ComposeApp|DataError|kmp-error-handling|initKoin|coreDataPlatformModule|EmptyResult}"
grep -rnE "$pattern" .claude/skills || echo "No matches."
