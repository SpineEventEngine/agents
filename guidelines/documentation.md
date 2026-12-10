# Documentation & comments

Language-specific API-documentation conventions live on dedicated pages:
[Javadoc](javadoc.md), [KDoc](kdoc.md), and [Protobuf](protobuf.md#api-documentation).
English grammar, punctuation, and spelling rules — for every language — are
catalogued in [English style](english-style.md).

## Commenting guidelines
- Avoid inline comments in production code unless necessary.
- Inline comments are helpful in tests.
- When using TODO comments, follow the format defined in
  [`todo-comments.md`](todo-comments.md).
- File and directory names should be formatted as code.
- Wrap KDoc / Javadoc body lines and Markdown body lines at the limit
  defined in `coding.md` frontmatter (`max-line-length`). See
  `coding.md § Line length` for the splitting strategy. Markdown table
  rows are exempt: a row cannot wrap.

## API documentation scope

KDoc and Javadoc describe the API as it appears to a consumer of the published
artifact. Keep them focused on behaviour, parameters, return values, and usage
examples.

Do **not** reference repository-internal locations from API docs:

- Build infrastructure paths such as `buildSrc/` or `config/` (the `config`
  repository, `config/buildSrc/`, and similar).
- Agent-facing material under `.agents/` — task plans, skill rules, review
  notes, conventions, or any other file rooted there.
- Branch names, commit SHAs, issue numbers, or other repo workflow artefacts.

These details are invisible to a consumer who only sees the artifact's
sources/Javadoc/KDoc and rot quickly as the repository evolves. If the rationale
for an API decision lives in such a file, summarise the *outcome* in the
KDoc instead of linking to the source. Cross-repository parity notes and
work-in-progress justifications belong in the task plan under
`.agents/tasks/`, not in the published API documentation.

### No doc links to `buildSrc` / `config` types

The prohibition above covers *symbol references*, not just textual path
mentions. Do **not** point a KDoc/Javadoc link at a type that lives in
`buildSrc` or the `config` repository's `buildSrc`:

- KDoc: `[KoverConfig]`, `[io.spine.gradle.report.coverage.KoverConfig]`, or
  `[text][io.spine.gradle.report.coverage.KoverConfig]`.
- Javadoc: `{@link …}`, `{@linkplain …}`, or `@see …` to such a type.

`buildSrc` is a *separate compilation unit* that is not on the classpath Dokka
sees when it documents a published module. Such a link can never resolve, and
because Dokka is configured to fail on warnings, the unresolved link breaks the
`dokkaGenerate` step in CI — the PR build runs it, with the **Publish to
Maven repositories** job as a backstop — even though `./gradlew build` (which
does not run Dokka) passes locally. The fully
qualified package (e.g. `io.spine.gradle.…`) contains no `buildSrc` substring,
so grepping for the path will not surface it.

Instead, demote the reference to a plain code span. Describe the behaviour in
prose without naming the internal `buildSrc`/`config` location (per the rule
above):

```kotlin
// Wrong — unresolved Dokka link, fails the Dokka run in CI:
/** [io.spine.gradle.report.coverage.KoverConfig] feeds the file into Kover. */

// Right — a code span has no link to resolve:
/** `KoverConfig` feeds the file into Kover. */
```

## No coupling through doc comments

A doc comment, in any language, states the contract of its own element. Do
**not** enumerate the code around the element — the functions or cases that
produce its input, its callers, or the consumers of its result ("used by …") —
when the code of the element does not depend on them. Such a list couples
pieces of code for no good reason: the doc has to change only because
something else did.

**The test:** would adding a new case elsewhere require editing this doc comment
while the code under it stays the same? If so, the doc is coupled. Remove the
enumeration rather than extend it, including one that already exists in a doc
comment you are editing. Do not search unrelated files for such lists.

It also helps to look from the other side: would a change there reach this code?
If so, the dependency is real, and the doc may describe it. If not, the doc
would become outdated with nothing here to reveal it, so leave the mention out.

```kotlin
// Wrong — each new kind of problem requires an edit here:
/**
 * @param problems The descriptions of the misplaced receptors, one per method,
 *   as [severalReceptorAnnotations], [unsupportedReceptorAnnotation],
 *   and [receptorAnnotationOnStatic] give them.
 */

// Right — says what the parameter is, not where it comes from:
/**
 * @param problems The descriptions of the misplaced receptors, one per method.
 */
```

The contract itself stays in the doc, even when it is a list or mentions
other code:

- The rules in the documentation of an annotation that defines them, or
  the values that a function accepts.
- A real dependency: a required order of calls, a value that must stay in sync
  with another one, or the moment when the framework calls a method.

## Protobuf doc comments

These rules cover every doc comment in a `.proto` file, whatever it
documents: the file as a whole, a message, a field, a `oneof`, an enum or enum
value, a service, or an RPC.

- A doc comment of **one paragraph** ends with its last line of text. Do
  **not** add a trailing empty comment line (`//`) after it.
- A doc comment of **two or more paragraphs** ends with a trailing empty
  comment line (`//`) after its last paragraph.

The copyright notice is not a doc comment and keeps its own layout.

Right — no `//` after one paragraph, a `//` after two:

```proto
// The catch-up has been started.
message CatchUpStarted {

    CatchUpId id = 1;
}

// The catch-up has moved to the `FINALIZING` status.
//
// The catch-up emits this event for itself.
//
message FinalizationStarted {

    CatchUpId id = 1;
}
```

Wrong — a `//` after one paragraph, none after two:

```proto
// The catch-up has been started.
//
message CatchUpStarted {

    CatchUpId id = 1;
}

// The catch-up has moved to the `FINALIZING` status.
//
// The catch-up emits this event for itself.
message FinalizationStarted {

    CatchUpId id = 1;
}
```

[Protobuf code style](protobuf.md#api-documentation) states the same rule and
shows it on messages and fields.

## Capitalisation in headers

Use sentence case for titles and headings, as recommended by the
[Material 3 design style guide][material3-style].

## Avoid widows, runts, orphans, or rivers

Agents should **AVOID** text flow patterns illustrated
on [this diagram](widow-runt-orphan.jpg).

[material3-style]: https://m3.material.io/foundations/content-design/style-guide/ux-writing-best-practices
