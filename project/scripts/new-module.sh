#!/usr/bin/env bash
# Create a module that uses a convention plugin, register it, then sync.
# Usage: new-module.sh <path> <kmp-library|cmp-library|cmp-feature>
#   new-module.sh feature:orders cmp-feature
#   new-module.sh core:analytics kmp-library
cd "$(dirname "$0")/../.." || exit 1

path="${1#:}"
type="$2"
case "$type" in
  kmp-library|cmp-library|cmp-feature) ;;
  *) echo "Usage: $0 <path> <kmp-library|cmp-library|cmp-feature>"; exit 2 ;;
esac
[[ "$path" =~ ^(core|feature):[a-z][A-Za-z0-9]*$ ]] || { echo "Path must be core:<name> or feature:<name>"; exit 2; }

dir="${path//://}"
name="${path##*:}"
[ -e "$dir/build.gradle.kts" ] && { echo "$dir already exists"; exit 1; }

# Only the source set root: packages are created together with their first file.
mkdir -p "$dir/src/commonMain/kotlin"
cat > "$dir/build.gradle.kts" <<EOF
plugins {
    alias(libs.plugins.convention.${type//-/.})
}

kotlin {
    android {
        namespace = "com.example.nutrisport.$name"
    }
}
EOF

# cmp-feature gets Compose through core:systemDesign; a plain cmp-library has to declare it,
# or the Compose compiler fails on its first Kotlin file.
[ "$type" = cmp-library ] && cat >> "$dir/build.gradle.kts" <<'EOF'

kotlin {
    sourceSets {
        commonMain.dependencies {
            implementation(libs.bundles.compose)
        }
    }
}
EOF

# Add a final newline first if settings.gradle.kts lacks one.
[ -n "$(tail -c1 settings.gradle.kts)" ] && echo >> settings.gradle.kts
echo "include(\":$path\")" >> settings.gradle.kts

echo "Created $dir. To use it, add implementation(projects.${path//:/.}) to the dependent module."
exec bash .claude/scripts/gradle-sync.sh ":$path:assemble"
