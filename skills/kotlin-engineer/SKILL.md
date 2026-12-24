---
name: kotlin-engineer
description: >
  Encodes the project's Kotlin 2.x implementation policy and the pitfalls that
  recur in review. Use whenever writing, modifying, refactoring, or explaining
  Kotlin code, especially coroutines, Flow, null-safety, Java interop, Gradle
  Kotlin DSL, and public API design.
---

# Kotlin — policy & pitfalls

Baseline Kotlin knowledge (data/sealed/value classes, scope functions, null-safety operators, extension functions, `suspend`, `Flow`, `when` exhaustiveness) is assumed. This skill does not teach the language — it encodes the project policy and the traps that keep appearing in code review.

## When to Use

Use `kotlin-engineer` for implementation work in Kotlin or Kotlin DSL:

- Writing or changing `.kt`, `.kts`, or Kotlin Multiplatform source.
- Refactoring Java-style Kotlin into idiomatic Kotlin.
- Designing public Kotlin APIs, result/state types, or domain identifiers.
- Touching coroutines, `Flow`, `StateFlow`, `SharedFlow`, suspend functions, or
  cancellation behavior.
- Reviewing Kotlin code for correctness.

This skill is the baseline for the Kotlin *inside* a test body too. But the
test-writing conventions themselves — JUnit 5 + Kotest structure, `Spec` / `XKtSpec`
naming, the backticked `@Nested` layout, and `testlib` helpers — live in
`.agents/skills/kotlin-jvm-tester/SKILL.md`. Defer there when writing or reviewing
test code.

## Fast Path for Agents

1. Run the setup check below only for non-trivial Kotlin changes or when the
   module's Kotlin/JDK/tooling baseline is unclear.
2. Apply the MUST / MUST NOT rules while editing.
3. Load only the reference file that matches the risky part of the task:
   coroutines, API idioms, or build setup.
4. Verify with the narrowest relevant Gradle compile/test task.

## Setup Check

Run this before non-trivial Kotlin changes, or when the module's
Kotlin/JDK/tooling baseline is unclear (see the Fast Path above):

1. **Kotlin version** — target 2.x when possible. Check `build.gradle(.kts)` (`kotlin("jvm") version "2.x"`) or `libs.versions.toml`.
2. **JDK target** — Use JDK 21+ for virtual threads or JDK 17+ for record interop.
3. **Lint** — `detekt` / `ktlint` configured? Follow the existing rules; don't introduce new violations.
4. **Build wrapper** — use `./gradlew`

## MUST DO

- **Null-safety via `?`, `?.`, `?:`, `let`, `requireNotNull`.** Use `!!` only when null is a true contract violation — document why on the same line.
- **Sealed hierarchies** for closed result / state types (`sealed interface Result { data class Success(...); data class Failure(...) }`) + exhaustive `when` without `else`.
- **Value classes (`@JvmInline value class`)** for domain identifiers (`UserId`, `Email`) — zero-overhead type-safety.
- **`data class` only for pure value types.** Not for entities, services, or anything with behavior / lifecycle.
- **Structured concurrency** — inject `CoroutineScope`, use `coroutineScope { }` / framework scopes (`viewModelScope`). Never `GlobalScope.launch`.
- **Always rethrow `CancellationException`** in generic `catch (e: Exception)` blocks — swallowing it disables cancellation.
- **Expose read-only Flow types** — `val state: StateFlow<X> = _state.asStateFlow()`. Never leak `MutableStateFlow` / `MutableSharedFlow` from an API.
- **`withContext(Dispatchers.IO)` / `Default`** for blocking / CPU work inside suspend. Encapsulate dispatcher choice in the repository / data-source layer — not at call sites.
- **Immutability by default** — `val` over `var`, `List` over `MutableList` in public API, `copy()` on data classes instead of mutation.
- **Name an argument when its value does not tell what it is** — a bare `null`, a Boolean,
  a number, or one of several arguments of the same type that could be swapped unnoticed.
  Do not name it when the name only repeats the variable, even if the types match:
  `FilterContext(operation, parent, field)`, not
  `FilterContext(operation = operation, parent = parent, field = field)`. Keep a name that the call
  needs, such as after a skipped default parameter. The number of arguments alone is not a reason
  to name them. Where Kotlin does not accept names, as in calls to Java code or through function
  types, put a value that needs explaining in a `val` of the parameter's type with a clear name.
- **Deprecated API only on the operator's explicit instruction.** When a human operator directs
  you to use a deprecated API, confine the call to the narrowest scope and suppress the warning
  right there — `@Suppress("DEPRECATION")` (`"DEPRECATION_ERROR"` for error-level) followed by
  a comment on the same line that states only why the deprecated API is still needed and which
  replacement to migrate to, e.g.
  `@Suppress("DEPRECATION") // Backward compatibility with Order.legacyId; migrate to Order.id.`
  That comment, like any other code, comment, or doc comment, must not name or allude to the
  person, role, or instruction that sanctioned the change — no "as decided by the repository
  owner", "per the operator's instruction", or "approved by …". Who decided belongs in the ADR,
  issue, or PR description, not in the source.
- **Main declaration first.** Put the public type a file is named after at the top; `private` /
  `internal` top-level functions, properties, and helper types go below it. Top-level declarations
  live in the file facade class (`XxxKt`), so their source position does not affect the class's
  initialization — enum entries may use `private` values declared below the enum. See
  `.agents/guidelines/kotlin-code-style.md` § "Main declaration first".
- **Comments on annotations trail them.** A comment explaining an annotation, such as a
  suppression's reason, goes after it on the same line — never on its own line above it — and
  has no `Reason:` prefix. When the line gets too long, wrap the annotation's arguments one per
  line and put the comment after the closing `)`.
  See `.agents/guidelines/kotlin-code-style.md` § "Comments on annotations".
- **KDoc states the contract of its own element.** When writing or editing KDoc, follow
  `.agents/guidelines/documentation.md`, including its "No coupling through doc comments" section.

## MUST NOT DO

- **No `!!`** without a commented reason. Refactor to `?.let { }` / `requireNotNull(x) { "why" }`.
- **No `runBlocking` in production** — only in `main` and tests. Inside a suspend function it's always a bug.
- **No `GlobalScope.launch` / `GlobalScope.async`** — leaks, no structured cancellation.
- **No swallowing `CancellationException`.** `try/catch(Exception)` without a cancellation rethrow silently disables cancellation.
- **No `.first()` / `.single()` on a hot `Flow`** without a timeout — a source that never emits hangs the coroutine forever.
- **No `async { }.await()` sequentially** when you want parallelism — it's the same as calling `suspend` directly. Use `coroutineScope { val a = async { .. }; val b = async { .. }; a.await() + b.await() }`.
- **No `Dispatchers.Main` / `Dispatchers.IO` references from common / multiplatform code** unless the module is JVM-only.
- **No platform-type leaks (`String!`)** in public API — annotate Java interop returns with `@NotNull` / `@Nullable` on the Java side, or cast explicitly.
- **No catching `Throwable`** — you'll catch `OutOfMemoryError`, `StackOverflowError`, and cancellation. Use `Exception` and rethrow cancellation.
- **No `lateinit var` on primitives or nullable types** — compile error. Use `Delegates.notNull()` for primitives.
- **No deprecated API in new or changed code** without that explicit instruction — reach for the replacement named in the `@Deprecated` / `ReplaceWith` message or the library's migration notes instead.

## Reference Guide

| Load when                                                                                                            | File                        |
|----------------------------------------------------------------------------------------------------------------------|-----------------------------|
| Async / reactive code — coroutines, Flow, StateFlow/SharedFlow, cancellation, testing                                | `references/coroutines.md`  |
| API design — scope functions, value/data/sealed classes, extension functions, inline/reified, delegates, `Result<T>` | `references/idioms.md`      |
| Gradle / tooling — Kotlin DSL, version catalogs, KSP vs kapt, multi-module layout, compiler plugins                  | `references/build-setup.md` |

## Output Format

When producing code: no fixed reply format. If a MUST rule shaped the change
in a way a reader would not expect, say so in one line.

When reviewing code: call out MUST-DO / MUST-NOT violations explicitly, except for the harmless
breaches of style rules described below, and suggest the minimal fix. End with a one-line
verdict — `APPROVE`, `APPROVE WITH CHANGES`, or `REQUEST CHANGES` — so orchestrators such as
`pre-pr` can aggregate the result. Use `APPROVE` when there is no MUST-rule violation to report.

Report a breach of a style rule — one about how the code reads, such as named arguments or
the choice of a scope function — only if it does harm in the code under review, and name that harm
in the finding. Otherwise, leave it out of both the findings and the verdict. Report every violation
of the other MUST DO / MUST NOT rules. These are not style rules in this sense:

- Correctness and API design: null-safety, coroutines, `Flow`, error handling, immutability.
- Conventions that are strict on purpose: deprecated API, "Main declaration first", comments on
  annotations, and KDoc.
