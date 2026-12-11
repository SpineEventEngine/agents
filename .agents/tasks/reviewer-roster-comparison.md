---
slug: reviewer-roster-comparison
branch: claude/eager-northcutt-ce1b4a
owner: claude
status: done
started: 2026-12-11
---

## Goal

Measure whether one reviewer that applies both Kotlin review skills (`kotlin-engineer` and
`spine-code-review`) does as well as the two parallel reviewer subagents that the pre-PR check
dispatches today. The outcome is this note. No skill, wrapper, or guideline was changed by
this experiment.

## Result in short

- **One reviewer does as well as two when both run on the session's model.** The merged
  reviewer found 19 of 24 reference defects. Two separate reviewers, both on the session's
  model, found 20 of 24. With one run per cell, that is a tie.
- **Today's pair found 10 of 24.** The gap comes from the model of `spine-code-review`, not from
  the number of reviewers. On Sonnet that reviewer found 3 reference defects in four diffs. On
  the session's model it found 14.
- **Merging onto Sonnet is clearly worse:** 2 of 22.
- **Cost.** Today's pair used 427,752 tokens on the four diffs. The merged reviewer used 680,840
  (1.6 times). Two reviewers on the session's model used 768,782 (1.8 times).
- **Noise and errors.** Two reviewers on the session's model produced the most noise (19 items,
  3 duplicates) and no false finding. The merged reviewer produced less noise (10 items) and the
  only wrong blocker of the experiment.
- **Recommendation: keep two reviewers.** Merging brings no gain in defects found. The lever is
  the model of `spine-code-review`; whether its recall is worth 1.8 times the tokens is the
  maintainer's call.

## Context

- Anthropic's article "Unhobbling agent harnesses" (8 Dec 2026) reports that one agent with
  skills often beats a fixed team of specialist subagents. The maintainer wants evidence before
  any change to the reviewer roster.
- `claude/commands/pre-pr.md` requires parallel dispatch of `kotlin-engineer` (`model: inherit`)
  and `spine-code-review` (`model: sonnet`). `skills/pre-pr/SKILL.md` § "4. Reviewers" already
  lets a single session run the reviewer skills one by one.
- Skills and guidelines under test: this repository at `610c1fc`.
- Session model: Claude Fable 5.2. "Sonnet" is whatever the `sonnet` alias resolved to on
  2026-12-11.

## Method

### Test diffs

Four real pull requests, each reviewed at a fixed commit against its merge base. Each was cloned
into a scratch directory with only two refs (`master` = base, `review` = head), so later fix
commits were not reachable. This repository's `skills/`, `guidelines/`, and `scripts/` were
copied into the clone's `.agents/shared/`. The sibling checkouts were only read.

| Case | Pull request | Reviewed commit | Changed lines | `.kt`/`.kts` | `.java` |
|---|---|---|---|---|---|
| S | `base-libraries` 980 | `a6fe5851e8` (final) | +85 −10 | 3 | 0 |
| M | `core-jvm` 1787 | `f28df8fa5d` (Codex and Copilot reviewed here) | +579 −85 | 7 | 6 |
| L | `core-jvm` 1800 | `73ec323c81` (human review requested changes) | +767 −40 | 11 | 4 |
| XL | `core-jvm` 1795 | `33bb77f23a` (human review requested changes) | +1,932 −224 | 23 | 8 |

### Configurations

| Name | What ran | Model |
|---|---|---|
| A | `kotlin-engineer` and `spine-code-review` agent types, started together | session + Sonnet |
| A-session | the same two agent types, `spine-code-review` moved to the session's model | session |
| B-session | one `general-purpose` subagent told to apply both skills in one pass | session |
| B-sonnet | the same single subagent | Sonnet |

All reviewers of a case got the same context block: repository root, base ref, changed-file
list, "build not run", and the version-check result. The B prompt added that no other reviewer
runs in parallel, so checks that a skill leaves to the other reviewer must be made.

Runs: 19 in total, in two rounds.

- **Round 1, 15 runs.** A and B-session on all four cases. B-sonnet on M, L, and XL; it was
  dropped on S because the full grid is 16 runs and the limit was 15.
- **Round 2, 4 runs, approved separately.** The control cell A-session: `spine-code-review` on
  the session's model, once per case. Its `kotlin-engineer` half is the round-1 run of A, which
  already used the session's model. It was not run again.

Every cell ran once.

### Reference defects

24 defects, from three sources:

1. **Pull-request reviews (8).** Inline comments by Copilot, Codex, or a human reviewer made at
   the reviewed commit, which the author then fixed in a later commit. Comments the author
   answered as "not reproducible" were left out.
2. **Own reading (10).** Violations of the two skills' rules that I found by reading the diffs
   and by a mechanical scan of added lines (line length, `!!`, Protobuf builders, suppressions).
3. **Pool (6).** Findings first raised by a round-1 run, which I then confirmed in the code.

The list was closed after round 1. Round 2 was graded against it unchanged.

A run's finding counts as:

- **found**: it names a reference defect, even as an advisory or a pointer to the other reviewer;
- **false**: it states something the code or the pull request's CI contradicts;
- **noise**: true or arguable, but an opinion with no rule behind it, out of the reviewer's
  scope, or not actionable;
- **duplicate**: the second report of one defect within the same configuration.

Tokens and wall time are the `subagent_tokens` and `duration_ms` figures of each subagent's
completion notification. For A and A-session, tokens are summed and wall time is the longer of
the two runs.

## Results per diff

`Found` and `Missed` count reference defects. Wall time is in seconds.

| Case | Config | Found | Missed | False | Noise | Duplicates | Tokens | Wall, s |
|---|---|---|---|---|---|---|---|---|
| S (2 defects) | A | 1 | 1 | 0 | 1 | 0 | 71,795 | 98 |
| S | A-session | 2 | 0 | 0 | 1 | 0 | 104,423 | 104 |
| S | B-session | 2 | 0 | 0 | 1 | 0 | 117,303 | 112 |
| M (9 defects) | A | 4 | 5 | 1 | 5 | 0 | 109,225 | 166 |
| M | A-session | 8 | 1 | 0 | 7 | 1 | 189,728 | 250 |
| M | B-sonnet | 1 | 8 | 0 | 5 | 0 | 94,988 | 45 |
| M | B-session | 8 | 1 | 0 | 3 | 0 | 163,913 | 292 |
| L (6 defects) | A | 4 | 2 | 0 | 6 | 2 | 116,868 | 201 |
| L | A-session | 5 | 1 | 0 | 7 | 2 | 210,780 | 334 |
| L | B-sonnet | 1 | 5 | 0 | 2 | 0 | 94,302 | 33 |
| L | B-session | 4 | 2 | 0 | 3 | 0 | 167,629 | 322 |
| XL (7 defects) | A | 1 | 6 | 0 | 0 | 0 | 129,864 | 165 |
| XL | A-session | 5 | 2 | 0 | 4 | 0 | 263,851 | 408 |
| XL | B-sonnet | 0 | 7 | 0 | 2 | 0 | 111,697 | 59 |
| XL | B-session | 5 | 2 | 1 | 3 | 0 | 231,995 | 481 |

## Totals

| Config | Cases | Found | Missed | False | Noise | Duplicates | Tokens | Wall, s |
|---|---|---|---|---|---|---|---|---|
| A | S, M, L, XL | 10 of 24 | 14 | 1 | 12 | 2 | 427,752 | 631 |
| A-session | S, M, L, XL | 20 of 24 | 4 | 0 | 19 | 3 | 768,782 | 1,096 |
| B-session | S, M, L, XL | 19 of 24 | 5 | 1 | 10 | 0 | 680,840 | 1,206 |
| A | M, L, XL | 9 of 22 | 13 | 1 | 11 | 2 | 355,957 | 533 |
| A-session | M, L, XL | 18 of 22 | 4 | 0 | 18 | 3 | 664,359 | 992 |
| B-session | M, L, XL | 17 of 22 | 5 | 1 | 9 | 0 | 563,537 | 1,094 |
| B-sonnet | M, L, XL | 2 of 22 | 20 | 0 | 9 | 0 | 300,987 | 136 |

Tokens by model:

| Config | Session model | Sonnet | Total | Relative to A |
|---|---|---|---|---|
| A | 295,138 | 132,614 | 427,752 | 1.0 |
| A-session | 768,782 | 0 | 768,782 | 1.8 |
| B-session | 680,840 | 0 | 680,840 | 1.6 |

All 19 runs together used 1,883,223 tokens: 1,409,579 in round 1 and 473,644 in round 2.

Found, by kind of defect:

| Kind | Total | A | A-session | B-session | B-sonnet |
|---|---|---|---|---|---|
| Logic defects known from pull-request reviews | 8 | 3 | 4 | 4 | 0 |
| Rule violations and confirmed pool findings | 16 | 7 | 16 | 15 | 2 of 14 |
| Should-fix or more severe (subset of both) | 10 | 4 | 6 | 6 | 1 |

Found by each reviewer of a pair:

| Config | `kotlin-engineer` | `spine-code-review` | Found only by `spine-code-review` |
|---|---|---|---|
| A | 9 | 3 (Sonnet) | 1 |
| A-session | 9 (same runs) | 14 (session model) | 11 |

## Record of every run

`Must / Should / Nit` are the counts each run reported. `kotlin-engineer` does not use those
sections: its rule violations are in the `Should` column, its advisories and nits in `Nit`.
The `kotlin-engineer` rows belong to both A and A-session.

| Case | Run | Model | Must | Should | Nit | Tokens | Tool calls | Wall, s | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| S | `kotlin-engineer` | session | 0 | 0 | 2 | 50,763 | 12 | 98 | APPROVE |
| S | A `spine-code-review` | Sonnet | 0 | 0 | 3 | 21,032 | 3 | 11 | APPROVE |
| S | A-session `spine-code-review` | session | 0 | 0 | 2 | 53,660 | 10 | 104 | APPROVE |
| S | B-session | session | 0 | 0 | 3 | 117,303 | 16 | 112 | APPROVE |
| M | `kotlin-engineer` | session | 0 | 2 | 4 | 74,683 | 11 | 166 | APPROVE WITH CHANGES |
| M | A `spine-code-review` | Sonnet | 0 | 0 | 3 | 34,542 | 5 | 20 | APPROVE WITH CHANGES |
| M | A-session `spine-code-review` | session | 0 | 5 | 5 | 115,045 | 24 | 250 | APPROVE WITH CHANGES |
| M | B-sonnet | Sonnet | 0 | 2 | 5 | 94,988 | 8 | 45 | APPROVE WITH CHANGES |
| M | B-session | session | 0 | 5 | 5 | 163,913 | 22 | 292 | APPROVE WITH CHANGES |
| L | `kotlin-engineer` | session | 0 | 1 | 6 | 75,898 | 15 | 201 | APPROVE WITH CHANGES |
| L | A `spine-code-review` | Sonnet | 0 | 0 | 5 | 40,970 | 8 | 27 | APPROVE WITH CHANGES |
| L | A-session `spine-code-review` | session | 0 | 1 | 7 | 134,882 | 30 | 334 | APPROVE WITH CHANGES |
| L | B-sonnet | Sonnet | 0 | 0 | 4 | 94,302 | 6 | 33 | APPROVE |
| L | B-session | session | 0 | 0 | 7 | 167,629 | 21 | 322 | APPROVE |
| XL | `kotlin-engineer` | session | 0 | 0 | 1 | 93,794 | 19 | 165 | APPROVE |
| XL | A `spine-code-review` | Sonnet | 0 | 0 | 3 | 36,070 | 9 | 27 | APPROVE |
| XL | A-session `spine-code-review` | session | 0 | 4 | 5 | 170,057 | 38 | 408 | APPROVE WITH CHANGES |
| XL | B-sonnet | Sonnet | 0 | 0 | 3 | 111,697 | 12 | 59 | APPROVE |
| XL | B-session | session | 1 | 1 | 7 | 231,995 | 43 | 481 | REQUEST CHANGES |

## Reference defects

Source: `PR` = pull-request review comment fixed later, `own` = my reading before the run
reported it, `pool` = raised by a round-1 run and confirmed.

Found by: `ke` = `kotlin-engineer` (in A and in A-session), `scr-n` = `spine-code-review` on
Sonnet (A), `scr-s` = `spine-code-review` on the session's model (A-session), `Bs` = B-session,
`Bn` = B-sonnet.

### S — `base-libraries` 980

| Id | Defect | Source | Found by |
|---|---|---|---|
| S1 | `camelCaseWords()` splits a one-letter or plural acronym (`"UserIDs"` gives `User`, `I`, `Ds`); not documented, not tested | pool | ke, Bs |
| S2 | Tests pass only `String`, though the function is declared on `CharSequence` | pool | scr-s, Bs |

### M — `core-jvm` 1787

| Id | Defect | Source | Found by |
|---|---|---|---|
| M1 | Comment sits above `@file:Suppress` in the test fixtures (`kotlin-engineer` rule) | own | ke, scr-s, Bn, Bs |
| M2 | KDoc of `checkNoDeprecatedResult` names its caller (doc-coupling rule) | own | ke, Bs |
| M3 | A deprecated instance returned through a wider declared type is now emitted | PR | scr-s, Bs |
| M4 | A deprecated type argument of a supertype is not detected | PR | Bs |
| M5 | A type variable bound by a deprecated type is not detected | PR | ke |
| M6 | Wildcard and array branches of `Type.classes()` have no test | own | scr-s, Bs |
| M7 | `DeprecatedResultError.replacements` is a mutable map for Java callers | pool | ke, Bs |
| M8 | String literals repeated in `DeprecatedResultSpec` (`coding.md`) | own | scr-s, Bs |
| M9 | Screaming-case constants in the spec's companion (`kotlin-code-style.md`) | own | scr-s, Bs |

### L — `core-jvm` 1800

| Id | Defect | Source | Found by |
|---|---|---|---|
| L1 | The name-based fallback mixes default parameters of namesake functions | PR | ke, scr-n, Bs |
| L2 | An override is blamed for a default value it only inherits | PR | none |
| L3 | Import out of order in `MethodExts.kt` | own | ke, scr-n, scr-s, Bn, Bs |
| L4 | The same package literal is declared in two specs (`coding.md`) | own | scr-n, scr-s, Bs |
| L5 | The plural text drops the article that the singular text keeps | own | scr-s, Bs |
| L6 | `parametersWithDefaultValues()` guards on `Metadata` presence only; its neighbour checks the class kind | own | ke, scr-s |

### XL — `core-jvm` 1795

| Id | Defect | Source | Found by |
|---|---|---|---|
| X1 | Java Protobuf builders for complete messages in a Kotlin spec (`spine-code-review` rule) | own | scr-s, Bs |
| X2 | `singleOrNull()` turns a reply with several messages into "no response" | PR | ke, Bs |
| X3 | `ExplainingLog` keeps every record for the lifetime of the fixture | PR | none |
| X4 | `Refused` carries log records and prints them in assertion failures | PR | none |
| X5 | `.contains(...).shouldBeFalse()` instead of a Kotest matcher | pool | scr-s, Bs |
| X6 | A string literal repeated in `AppQueryResultSubjectSpec` | pool | scr-s, Bs |
| X7 | `newBuilder()` on the type's line in Java specs (`java-code-style.md`) | pool | scr-s, Bs |

### Confirmed in round 2, outside the reference list

Two findings of `spine-code-review` on the session's model are real, and no round-1 run raised
them. They are not counted in any table, because the list was closed before round 2.

- **L:** the switch of three error texts from `Method.toString()` to `Methods.reference()` has
  no test. The existing tests assert only the end of the message or the error class.
- **XL:** a screaming-case constant in a fixture's companion (the same rule as M9).

### False findings

- **M, A `spine-code-review` (Sonnet):** asked to reorder two imports in `MethodResult.java`
  "because the diff touched this block". The diff does not touch the import block. The same
  report cites line 585 of a 154-line file.
- **XL, B-session:** `Must fix` for an unsuppressed spread operator in `AppBlackBox.kt:200`,
  "expected to fail detekt". The line was merged unchanged and both CI builds of the pull request
  passed. The run marked the item "not verified by a run", yet it was the sole reason for
  `REQUEST CHANGES`, which `pre-pr` would turn into `FAIL`.

## Observations

1. **The model explains the gap; merging does not.** With `spine-code-review` on the session's
   model, the pair found 20 of 24 and the merged reviewer 19 of 24. The two differ by three
   defects: the pair missed M4, the merged reviewer missed M5 and L6.
2. **`spine-code-review` behaves differently on the two models.** On Sonnet it took 11 to 27
   seconds and 3 to 9 tool calls per diff. On the session's model it took 104 to 408 seconds and
   10 to 38 tool calls. On XL the Sonnet run reported that it read two files in full and
   "skimmed the other changed files through the diff", although the skill requires reading each
   affected file fully. It missed the Protobuf-builder violation (X1), which the same skill found
   on the session's model.
3. **B-sonnet was no better than `spine-code-review` on Sonnet.** It finished in under a minute
   per diff and found 2 of 22.
4. **The pair on the session's model is the noisiest configuration.** 19 noise items and 3
   duplicates, against 10 and 0 for the merged reviewer. The stronger `spine-code-review` reports
   more opinions (naming of files and suites, pointers for other reviewers), and two reports
   overlap where one would not.
5. **The merged reviewer is 11% cheaper than the pair on the session's model.** 680,840 against
   768,782 tokens. One context reads the diff and the files once; two contexts read them twice.
6. **No configuration blocked a diff for a real reason.** Three defects that reviewers later had
   fixed (L2, X3, X4) were found by nobody in 19 runs. The only `REQUEST CHANGES` was the false
   one.
7. **The wait grows with the session's model.** The pre-PR check waits for the slowest reviewer.
   On XL that was 165 seconds for A, 408 for A-session, and 481 for B-session.

## Recommendation

**Keep two reviewers.** On the same model, one merged reviewer and two separate reviewers found
the same number of defects within the precision of this experiment. Merging therefore has no
measured benefit in defects found, and it would cost a new wrapper and a change to
`claude/commands/pre-pr.md`.

What the data does support:

- **Do not merge the reviewers onto Sonnet.**
- **The weak point of today's roster is the model of `spine-code-review`.** Setting
  `model: inherit` in `claude/agents/spine-code-review.md` doubled the defects found in this
  sample (10 to 20 of 24) for 1.8 times the tokens and 1.7 times the wait. Most of the gain is
  low-severity: of the 10 defects at Should-fix level or above, the count rose from 4 to 6.
- **Merging is a cost option, not a quality option.** If the token cost of two reviewers on the
  session's model is the concern, the merged reviewer gives the same recall for 11% fewer tokens
  and with less noise. Its one false blocker is a single event and cannot be attributed to
  merging.

No change was made. Whether the extra recall is worth the extra tokens is for the maintainer.

## Limits

- **Small sample.** Four diffs, three of them from `core-jvm` and from the same week of work on
  one feature area. 24 reference defects, 14 of them low severity or nits.
- **One run per cell.** Run-to-run variance was not measured. A difference of one or two defects
  means little, so 20 against 19 is a tie, not a ranking.
- **A-session reuses runs.** Its `kotlin-engineer` half is the same four runs as in A. Only the
  `spine-code-review` half is new.
- **Different wrapper for B.** B ran as `general-purpose`, which has another system prompt and
  the full tool set. The reviewers of A and A-session ran as their restricted agent types. No
  run edited a file; all four clones were clean after both rounds.
- **Reference lists are not blind.** Round-1 reports reached me while I was still reading the
  diffs. 6 of 24 defects entered through the pool, which favours the configuration that
  reported most in round 1 (B-session). Without the pool: B-session 13 of 18, A-session 14 of
  18, A 8 of 18. Round 2 was graded against a closed list, which works slightly against it.
- **One grader.** I classified every finding as found, false, or noise. The grader is the same
  model as the session-model reviewers. The noise counts are the softest numbers here.
- **Not every finding was checked.** I verified the findings counted as found or false. Items
  counted as noise were not all traced in the code.
- **No coroutine or `Flow` code.** None of the diffs touch coroutines, so the headline rules of
  `kotlin-engineer` were never exercised.
- **Only Kotlin-bearing diffs.** Java-only and build-only diffs, where `spine-code-review` runs
  alone, were not tested.
- **No builds.** "False" for the spread-operator finding rests on the pull request's CI result,
  not on a local detekt run.
- **Timing under different load.** Round 1 ran 7 or 8 subagents at once; round 2 ran 4. Wall
  times are therefore not strictly comparable between the rounds. Token counts are as reported
  by the harness; their split into input, output, and cached tokens is unknown, and prices were
  not applied.
- **Codex not tested.** The single-session path of `skills/pre-pr/SKILL.md` was approximated by
  a Claude subagent, not run in Codex.
- **`review-docs` left out.** Documentation findings were treated as out of scope.

## Plan

- [x] Read the two reviewer skills, their wrappers, `pre-pr`, and the eval method
- [x] Pick four diffs and prepare isolated clones
- [x] Get the go-ahead for 15 runs
- [x] Run A, B-session, and B-sonnet
- [x] Build the reference lists and grade every finding
- [x] Write this note
- [x] Get the go-ahead for the control cell and run it (4 runs)
- [x] Grade the control cell and revise the recommendation
- [ ] Repeat runs to measure variance (not requested)

## Log

- 2026-12-11 — diffs chosen, clones prepared, 15 runs approved by the user
- 2026-12-11 22:14 — 15 runs finished; graded inline; note written, left uncommitted
- 2026-12-11 22:29 — control cell (4 runs) approved by the user, run, and graded; the
  recommendation changed from "undecided" to "keep two reviewers"
- 2026-12-11 22:29 — raw run records and prompts are kept outside the repository, in the shared
  notes folder of the session group
- 2026-12-11 — the maintainer chose to keep two reviewers and to move `spine-code-review`
  to the session's model; `model: inherit` is set in `claude/agents/spine-code-review.md` on
  branch `claude/goofy-hellman-c55ad9` (pull request 67), which also carries this note
