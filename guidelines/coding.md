---
max-line-length: 100
---

# 🧾 Coding guidelines

## Core principles

- Adhere to Spine coding style guidelines: [Kotlin](kotlin-code-style.md),
  [Java](java-code-style.md), [Protobuf](protobuf.md), plus the Kotlin idioms below.
- Generate code that compiles cleanly and passes static analysis.
- Respect existing architecture, naming conventions, and project structure.
- Keep commits clear and incremental, with descriptive messages. Commit only
  with explicit authorization (see `safety-rules.md`).
- Include automated tests for any code change that alters functionality.

## Kotlin best practices

### ✅ Prefer
- **Kotlin idioms** over Java-style approaches:
  - Extension functions
  - `when` expressions
  - Smart casts
  - Data classes and sealed classes
  - Immutable data structures
- **Simple nouns** over composite nouns (`user` > `userAccount`)
- **Generic parameters** over explicit variable types (`val list = mutableListOf<Dependency>()`)
- **Java interop annotations** only when needed (`@file:JvmName`, `@JvmStatic`)
- **Kotlin DSL** for Gradle files
- **Kotlin Protobuf DSL** (`myMessage { field = value }`) over Java builder chains

### ❌ Avoid
- Mutable data structures
- Java-style verbosity (builders with setters)
- Java Protobuf builders in Kotlin code (`newBuilder()`, `toBuilder()`) unless interop requires them
- Redundant null checks (`?.let` misuse)
- Using `!!` unless clearly justified
- Type names in variable names (`userObject`, `itemList`)
- String duplication (use constants in companion objects)
- Mixing Groovy and Kotlin DSLs in build logic
- Reflection without an explicit approval (see `safety-rules.md`)

## Text formatting
- ✅ Replace double empty lines with a single empty line in the code.
- ✅ Remove trailing space characters in the code.

## Line length

The line-length limit is the **`max-line-length` value in this file's
frontmatter** — the single source of truth. It lives
under `.agents/`, which floats to every Spine repo, so the limit is
available even in repositories that have no build. Read it once at the
start of a session and treat it as a session-local constant.

Repositories with a Gradle/detekt build also carry detekt's `MaxLineLength`
rule in `buildSrc/quality/detekt-config.yml`; that is what actually breaks
`./gradlew build`, and it must hold the same number as `max-line-length`
here. If the two ever differ, treat it as a Should-fix and realign the
detekt config with this guideline.

### Severity

- **Must fix** — non-comment `.kt` / `.kts` lines over the limit **in a repo
  that has a detekt build gate** (`buildSrc/quality/detekt-config.yml` is
  present): detekt flags them and they break `./gradlew build`.
  `excludeCommentStatements: true` exempts comment and KDoc-body lines from
  that break.
- **Should fix** — everything else over the limit: `.kt` / `.kts` lines in a
  repo with **no** detekt build gate (nothing breaks, but wrap for
  consistency), KDoc / Javadoc body lines (any source extension), `.java`
  lines, `.proto` lines, and Markdown body lines.

### Splitting strategy

- **String literals** (including URLs inside strings): split at a
  meaningful boundary into two or more `+`-concatenated pieces. Never
  truncate or drop characters.

  ```kotlin
  val ref = "https://github.com/SpineEventEngine/config/blob/master/" +
      "buildSrc/quality/detekt-config.yml"
  ```

- **Other unbreakable tokens** (a `[name][some.long.FQN]` link in KDoc,
  a long generated identifier): prefer a restructure — an intermediate
  `val`, a reference-style Markdown link, or an alias. When no
  restructure is reasonable, annotate the declaration with
  `@Suppress("MaxLineLength")` followed by a brief comment on the same
  line that says why. Use `@file:Suppress("MaxLineLength")` only for
  file-scope cases such as a long import that cannot be aliased.

- **An annotation with a trailing comment** (the reason for a suppression,
  say): wrap the annotation's arguments, one per line, and keep the comment
  after the closing parenthesis. Never move the comment to its own line
  above the annotation. See [Kotlin](kotlin-code-style.md#comments-on-annotations)
  and [Java](java-code-style.md#put-the-comment-after-the-annotation)
  code style.

### Scope

- **Generated sources are exempt.** Do not wrap or flag lines under
  `**/generated/**` or `**/generated-proto/**`.
- **Markdown table rows are exempt.** A row cannot wrap without breaking
  the table, so it stays on one line however long. Shorten a cell when
  that reads better, not to meet the limit.
- **Changed lines only.** At review time, wrap and report only lines the
  diff touches; pre-existing long lines are out of scope.

