#!/usr/bin/env bash
#
# Verifies that a feature branch which differs from the base ref also
# bumps `version.gradle.kts` strictly above the base version. Mirrors the
# universal "every branch advances the version" policy: a branch with any
# changes is a candidate for publishing — sometimes the only change is the
# bump itself, used to retry a publish that failed because Maven
# repositories were overloaded.
#
# Exit codes:
#   0 — OK: repo has no root `version.gradle.kts`, OR branch has no diff
#       vs base, OR working-tree version is strictly greater than base
#       version.
#   1 — Block: branch differs from base but version is unchanged or
#       decreased. Stderr points to `/bump-version`.
#   2 — Configuration error (bad base ref, parse failure). Stderr explains.
#
# Inputs (env, all optional):
#   VERSION_BUMPED_BASE   Base ref to compare against, taken as given (e.g.
#                         a release branch). Default: the trunk, resolved as
#                         "Default base ref" below describes.
#   VERSION_BUMPED_KEY    Name of the `extra` property holding the
#                         publishing version (e.g. `versionToPublish`,
#                         `validationVersion`, `bootstrapVersion`). When
#                         set, bypasses auto-discovery. Useful for repos
#                         that don't follow the `version = extra["…"]`
#                         pattern in `build.gradle.kts`.
#   VERSION_BUMPED_QUIET  When `1`, suppress the "OK" line on stdout.
#                         The publish-version-gate hook sets this.
#
# Default base ref:
#   The most advanced trunk ref the repository has. Of `origin/master`,
#   `origin/main`, `master` and `main`, the script takes those that exist,
#   drops every one strictly behind another (an ancestor of it, at a
#   different commit), and uses the first one left in that order. So
#   `origin/<trunk>` wins when the local branch is level with it, behind it,
#   or diverged from it; the local branch wins only when it is ahead by
#   unpushed commits.
#
#   A trunk ref nobody updates lags for days: the local trunk of the main
#   checkout behind an app worktree or of a long-lived clone, or a branch
#   left over from a `master` -> `main` rename — local, or remote-tracking,
#   since a fetch prunes nothing by default. Comparing against such a ref
#   reads the version the trunk already published as a bump. Its name does
#   not tell that it lags, and neither does `origin/HEAD`, which a fetch
#   never moves once it exists. Its ancestry does: a lagging ref, of any
#   name, is an ancestor of the live trunk.
#
#   The script never fetches, so the hook stays offline-safe: remote-tracking
#   refs are as current as the last fetch, and a repository without them uses
#   its local trunk. Ancestry cannot rule out a leftover that shares no
#   history with the live trunk (a `main` started afresh): delete it, or set
#   `VERSION_BUMPED_BASE`. Fetch and set it, too, when the exact merge target
#   matters.
#
# Publishing-key discovery:
#   The publishing version's variable name varies across Spine repos
#   (`versionToPublish`, `validationVersion`, `compilerVersion`, …).
#   `version.gradle.kts` may also declare other `extra.set("xxxVersion", …)`
#   entries (or the legacy `val xxxVersion by extra(...)`) that are *dependency*
#   versions of other Spine modules — not this project's own publishing version
#   — so the key cannot be picked by inspecting `version.gradle.kts` alone.
#
#   The canonical source is `build.gradle.kts`, which assigns
#   `version = extra["KEY"]!!`. This script scans for that pattern,
#   picks the unique key, and parses its value from `version.gradle.kts`.
#   If `build.gradle.kts` does not contain such a line, the script falls
#   back to `versionToPublish`. Set `VERSION_BUMPED_KEY` to override.
#
# Notes:
#   * Companion to the Gradle task `checkVersionIncrement` (see
#     `buildSrc/.../publish/CheckVersionIncrement.kt`). The Gradle task
#     asks "is this version already in remote Maven metadata?" — this
#     script asks the simpler local question "has this branch advanced
#     the version vs base?". The two checks are complementary; neither
#     subsumes the other.
#   * The working tree is included in the change-detection so the gate
#     reflects what `./gradlew build` would actually publish.
#
set -eu

repo_root=$(git rev-parse --show-toplevel 2>/dev/null) || {
  echo "version-bumped: not inside a git repository" >&2
  exit 2
}
cd "$repo_root"

version_file="version.gradle.kts"

# --- N/A: not a versioned project ----------------------------------------
if [ ! -f "$version_file" ]; then
  [ "${VERSION_BUMPED_QUIET:-0}" = "1" ] || echo "version-bumped: N/A (no root version.gradle.kts)"
  exit 0
fi

# --- Resolve base ref ----------------------------------------------------
# Prints the default base ref (see "Default base ref" in the header), or
# returns 1 when there is no trunk, local or on `origin`.
default_base() {
  local refs=() shas=() ref sha i j
  for ref in refs/remotes/origin/master refs/remotes/origin/main refs/heads/master refs/heads/main; do
    if sha=$(git rev-parse --verify --quiet "$ref^{commit}"); then
      refs+=("$ref")
      shas+=("$sha")
    fi
  done
  [ "${#refs[@]}" -gt 0 ] || return 1
  # The first ref that no other is strictly ahead of. One always remains:
  # strict ancestry cannot run in a circle.
  for i in "${!refs[@]}"; do
    for j in "${!refs[@]}"; do
      if [ "${shas[i]}" != "${shas[j]}" ] \
          && git merge-base --is-ancestor "${shas[i]}" "${shas[j]}" 2>/dev/null; then
        continue 2
      fi
    done
    printf '%s' "${refs[i]#refs/*/}"
    return 0
  done
}

# Inside `if`, a failing `default_base` does not trip `set -e`, whose exit
# status 1 would read as a block.
base="${VERSION_BUMPED_BASE:-}"
if [ -z "$base" ] && ! base=$(default_base); then
  echo "version-bumped: no master or main branch, local or on origin; set VERSION_BUMPED_BASE" >&2
  exit 2
fi

if ! git rev-parse --verify --quiet "$base" >/dev/null; then
  echo "version-bumped: base ref '$base' does not resolve" >&2
  exit 2
fi

# When we are on the base branch itself, there is nothing to gate.
# Strip only the leading remote segment (`origin/release/2.0` -> `release/2.0`)
# rather than every path segment (`${base##*/}` would yield `2.0`), so a
# checkout of a multi-segment release branch is still recognised as its base.
current_branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "")
if [ "$current_branch" = "$base" ] || [ "$current_branch" = "${base#*/}" ]; then
  [ "${VERSION_BUMPED_QUIET:-0}" = "1" ] || echo "version-bumped: on base branch ($current_branch); nothing to gate"
  exit 0
fi

merge_base=$(git merge-base HEAD "$base" 2>/dev/null) || {
  echo "version-bumped: cannot find merge-base of HEAD and '$base'" >&2
  exit 2
}

# --- Detect any branch divergence vs base (committed/worktree/untracked) -
committed=$(git diff --name-only "$merge_base"..HEAD 2>/dev/null || true)
worktree=$(git diff --name-only HEAD 2>/dev/null || true)
untracked=$(git ls-files --others --exclude-standard 2>/dev/null || true)

if [ -z "$committed" ] && [ -z "$worktree" ] && [ -z "$untracked" ]; then
  [ "${VERSION_BUMPED_QUIET:-0}" = "1" ] || echo "version-bumped: no changes vs $base"
  exit 0
fi

# --- Discover the publishing-version key ---------------------------------
# Source of truth is `build.gradle.kts` (or `build.gradle`). Two shapes are
# recognised, in order:
#
#   a) version = extra["KEY"]
#   b) version = IDENTIFIER         (with `val IDENTIFIER ... by extra` nearby)
#
# Single or double quotes are accepted in shape (a). If multiple distinct
# keys appear across shapes, the script refuses to guess and asks the user
# to set VERSION_BUMPED_KEY.
#
# Return codes:
#   0 — printed a unique key on stdout
#   1 — no candidates found (caller should fall back)
#   2 — ambiguous; diagnostic already on stderr
discover_key() {
  local files keys_a keys_b keys count
  files=""
  [ -f build.gradle.kts ] && files="build.gradle.kts"
  [ -f build.gradle ] && files="$files build.gradle"
  [ -z "$files" ] && return 1
  # Shape (a): version = extra["KEY"]
  # Anchored to start-of-line (modulo leading whitespace) so that comments
  # like `// version = extra["x"]` and identifiers like `fooversion = ...`
  # don't produce false matches.
  # shellcheck disable=SC2086
  keys_a=$(grep -hE '^[[:space:]]*version[[:space:]]*=[[:space:]]*extra[[:space:]]*\[[[:space:]]*["'"'"'][^"'"'"']+["'"'"']' $files 2>/dev/null \
      | sed -nE 's/.*extra[[:space:]]*\[[[:space:]]*["'"'"']([^"'"'"']+)["'"'"'].*/\1/p')
  # Shape (b): version = IDENTIFIER (bare Kotlin identifier, no '[' or '"').
  # Only accept the identifier if the same file also declares
  # `val IDENTIFIER[: String]? by extra` — otherwise it's a plain local
  # variable (common in Groovy `build.gradle`), not an `extra` property we
  # can resolve in `version.gradle.kts`.
  local candidates_b cand
  # shellcheck disable=SC2086
  candidates_b=$(grep -hE '^[[:space:]]*version[[:space:]]*=[[:space:]]*[A-Za-z_][A-Za-z0-9_]*[[:space:]]*$' $files 2>/dev/null \
      | sed -nE 's/^[[:space:]]*version[[:space:]]*=[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*$/\1/p')
  keys_b=""
  for cand in $candidates_b; do
    # shellcheck disable=SC2086
    if grep -hE "^[[:space:]]*val[[:space:]]+${cand}([[:space:]]*:[[:space:]]*String)?[[:space:]]+by[[:space:]]+extra([^A-Za-z0-9_]|\$)" $files >/dev/null 2>&1; then
      keys_b="${keys_b}${cand}
"
    fi
  done
  keys=$(printf '%s\n%s' "$keys_a" "$keys_b" | sed '/^$/d' | sort -u)
  [ -z "$keys" ] && return 1
  count=$(printf '%s\n' "$keys" | wc -l | tr -d ' ')
  if [ "$count" -gt 1 ]; then
    {
      echo "version-bumped: ambiguous publishing key in build scripts:"
      while IFS= read -r k; do printf '  %s\n' "$k"; done <<< "$keys"
      echo "  Set VERSION_BUMPED_KEY to disambiguate."
    } >&2
    return 2
  fi
  printf '%s' "$keys"
}

key="${VERSION_BUMPED_KEY:-}"
if [ -z "$key" ]; then
  set +e
  key=$(discover_key)
  rc=$?
  set -e
  if [ "$rc" = "2" ]; then
    exit 2
  fi
  if [ "$rc" != "0" ] || [ -z "$key" ]; then
    key="versionToPublish"
  fi
fi

# --- Parse a version property from a Gradle file content -----------------
# Resolves the string bound to `KEY`, handling both the current
# `extra.set("KEY", …)` spelling and the legacy `val KEY by extra(…)` delegate
# that Gradle deprecated. Three value shapes (per
# .agents/skills/bump-version/SKILL.md step 2):
#   1. a literal:            extra.set("KEY", "X")   /  val KEY[: String]? by extra("X")
#   2. an alias to a source: extra.set("KEY", SRC)   /  val KEY[: String]? by extra(SRC)
#   3. …whose source SRC is a literal (either spelling) or a plain `val SRC = "X"`.
# The key name is parameterized so that any project-specific name works
# (versionToPublish, validationVersion, bootstrapVersion, botVersion, …).
parse_version() {
  local content="$1" name="$2"
  local v varName
  # Shape 1 — literal. Current `extra.set` spelling first, then legacy `by extra`.
  v=$(printf '%s' "$content" \
      | grep -E "extra\.set\([[:space:]]*\"${name}\"[[:space:]]*,[[:space:]]*\"" \
      | head -n1 \
      | sed -nE 's/.*extra\.set\([^,]*,[[:space:]]*"([^"]+)".*/\1/p')
  if [ -z "$v" ]; then
    v=$(printf '%s' "$content" \
        | grep -E "val[[:space:]]+${name}([[:space:]]*:[[:space:]]*String)?[[:space:]]+by[[:space:]]+extra\(\"" \
        | head -n1 \
        | sed -nE 's/.*extra\("([^"]+)".*/\1/p')
  fi
  if [ -n "$v" ]; then
    printf '%s' "$v"
    return 0
  fi
  # Shapes 2 & 3 — alias. Extract the source identifier, current spelling then legacy.
  varName=$(printf '%s' "$content" \
      | grep -E "extra\.set\([[:space:]]*\"${name}\"[[:space:]]*,[[:space:]]*[A-Za-z_]" \
      | head -n1 \
      | sed -nE 's/.*extra\.set\([^,]*,[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*\).*/\1/p')
  if [ -z "$varName" ]; then
    varName=$(printf '%s' "$content" \
        | grep -E "val[[:space:]]+${name}([[:space:]]*:[[:space:]]*String)?[[:space:]]+by[[:space:]]+extra\(" \
        | head -n1 \
        | sed -nE 's/.*extra\(([A-Za-z_][A-Za-z0-9_]*)\).*/\1/p')
  fi
  if [ -n "$varName" ]; then
    # Source literal — `extra.set` spelling, then legacy `by extra`.
    v=$(printf '%s' "$content" \
        | grep -E "extra\.set\([[:space:]]*\"${varName}\"[[:space:]]*,[[:space:]]*\"" \
        | head -n1 \
        | sed -nE 's/.*extra\.set\([^,]*,[[:space:]]*"([^"]+)".*/\1/p')
    if [ -z "$v" ]; then
      v=$(printf '%s' "$content" \
          | grep -E "val[[:space:]]+${varName}([[:space:]]*:[[:space:]]*String)?[[:space:]]+by[[:space:]]+extra\(\"" \
          | head -n1 \
          | sed -nE 's/.*extra\("([^"]+)".*/\1/p')
    fi
    if [ -n "$v" ]; then
      printf '%s' "$v"
      return 0
    fi
    # Source plain val — `val SRC[: String]? = "X"`.
    v=$(printf '%s' "$content" \
        | grep -E "val[[:space:]]+${varName}([[:space:]]*:[[:space:]]*String)?[[:space:]]*=[[:space:]]*\"" \
        | head -n1 \
        | sed -nE 's/.*=[[:space:]]*"([^"]+)".*/\1/p')
    if [ -n "$v" ]; then
      printf '%s' "$v"
      return 0
    fi
  fi
  return 1
}

head_content=$(cat "$version_file" 2>/dev/null || true)
head_version=$(parse_version "$head_content" "$key" || true)
if [ -z "$head_version" ]; then
  echo "version-bumped: cannot parse '$key' from working-tree $version_file" >&2
  exit 2
fi

# Base content may legitimately not exist (file newly introduced).
base_content=$(git show "$base:$version_file" 2>/dev/null || true)
if [ -z "$base_content" ]; then
  [ "${VERSION_BUMPED_QUIET:-0}" = "1" ] || echo "version-bumped: $version_file newly introduced at $head_version; treating as bumped"
  exit 0
fi

base_version=$(parse_version "$base_content" "$key" || true)
if [ -z "$base_version" ]; then
  echo "version-bumped: cannot parse '$key' from $base:$version_file" >&2
  exit 2
fi

# --- Version ordering ----------------------------------------------------
# Orders versions as `VersionComparator` and `IncrementGuard` of the shared build
# configuration (`config`'s `buildSrc`) do for the `Version Guard` CI check:
#   2.0.0-M1 < 2.0.0-M2-SNAPSHOT.001 < 2.0.0-M2 < 2.0.0-RC1 < 2.0.0
# `scripts/revalidate-versions.sh` in `config` has a counterpart of these functions.

# Rewrites a version so that `sort -V` orders it as `VersionComparator` does:
#   * lower-cases it, as qualifiers compare case-insensitively;
#   * drops a `.` or `-` between a letter and a digit: `M.9` is `M9`;
#   * joins `snapshot` to a preceding qualifier with `~`, which `sort -V` puts
#     before anything else, even the end of a line: `M2-SNAPSHOT.1` < `M2`.
#     The separator may be absent after a digit: `M2SNAPSHOT.1`;
#   * drops leading zeros, so that equal versions become equal strings: GNU and
#     BSD `sort` break a tie such as `M09` and `M9` differently, even with `-s`.
normalize_version() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]' \
    | sed -E -e 's/([a-z])[.-]([0-9])/\1\2/g' \
             -e 's/(-.*[0-9])snapshot([^a-z]|$)/\1-snapshot\2/' \
             -e 's/(-.*)[.-]snapshot([^a-z]|$)/\1~snapshot\2/' \
             -e 's/(^|[^0-9])0+([0-9])/\1\2/g'
}

# Is $1 strictly greater than $2? `sort -V` compares every number as a number
# (`SNAPSHOT.1000` > `SNAPSHOT.999`, `M10` > `M9`), and ranks `RC` above `M` by
# the alphabet. It ranks a release below its own pre-releases, though, so that
# case is handled apart.
version_gt() {
  local a b
  a=$(normalize_version "$1")
  b=$(normalize_version "$2")
  [ "$a" = "$b" ] && return 1
  local a_rel="${a%%-*}" b_rel="${b%%-*}"
  if [ "$a_rel" = "$b_rel" ]; then
    [ "$a" = "$a_rel" ] && return 0
    [ "$b" = "$b_rel" ] && return 1
  fi
  [ "$(printf '%s\n%s\n' "$a" "$b" | sort -V | tail -n1)" = "$a" ]
}

# Is $1 a milestone or a release candidate of the release whose snapshot line $2
# belongs to (`2.0.0-M1` over `2.0.0-SNAPSHOT.478`), or a snapshot of such
# a pre-release (`2.0.0-M1-SNAPSHOT.001`)? It follows every snapshot of that line,
# though `sort -V` ranks `M` and `RC` below `SNAPSHOT`.
# Mirrors `IncrementGuard.leavesSnapshotLine`.
leaves_snapshot_line() {
  local release="${2%%-*}"
  case "$2" in "$release-SNAPSHOT."*) ;; *) return 1 ;; esac
  printf '%s\n' "$1" | grep -qE "^${release//./\\.}-(M|RC)[0-9]+(-SNAPSHOT[.-][0-9]+)?\$"
}

if leaves_snapshot_line "$head_version" "$base_version" \
    || version_gt "$head_version" "$base_version"; then
  cmp="greater"
elif version_gt "$base_version" "$head_version"; then
  cmp="lesser"
else
  cmp="equal"
fi

if [ "$cmp" = "greater" ]; then
  [ "${VERSION_BUMPED_QUIET:-0}" = "1" ] || echo "version-bumped: OK ($key: $base_version on $base -> $head_version)"
  exit 0
fi

cat >&2 <<EOF
version-bumped: BLOCK — branch differs from $base
  but $version_file '$key' is $cmp ($base_version vs $head_version).

  Publishing now would overwrite the Maven Local artifact at
  $base_version, which integration tests in consumer repos may rely on.

  Run /bump-version (or invoke /version-bumped to auto-recover).
  See .agents/guidelines/version-policy.md and .agents/skills/bump-version/SKILL.md.
EOF
exit 1
