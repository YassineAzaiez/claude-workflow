#!/usr/bin/env bash
# Show where errors are produced, caught and mapped in Kotlin sources.
cd "$(dirname "$0")/../.." || exit 1
grep -rnE 'ApiResult\.Error|Result\.Error|catch \(|toDomainResult|runFirestoreCatching|retryWithExponentialBackoff' \
  --include='*.kt' --exclude-dir=build core feature shared
