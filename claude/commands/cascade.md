---
description: >
  Drive the active cascade wave one iteration (status → next → act → await)
argument-hint: "[wave-slug]"
allowed-tools: Read, Write, Edit, Grep, Glob, Agent, Bash(./cascade:*)
---

**Summit-only.** This command drives waves from the `summit` superproject; in any
other repository (no `./cascade` at the root) reply that cascades run from `summit`
and stop.

Drive the active cross-repository cascade wave (`docs/rollout/rebuild.md`). The
wave slug may be given as an argument: `/cascade <wave-slug>`; otherwise the
single active manifest under `.agents/tasks/cascade-*.json` is used (export
`CASCADE_WAVE=<slug>` when several exist).

**Session grant (per `.agents/guidelines/safety-rules.md`, carried by this loop
prompt):** for the branches of the active wave only, the commits produced by
`./cascade` subcommands and by the skills it names on exit 3 (`bump-version`,
`cascade-adapt`) are authorized, as are the `git push` and `gh pr create`
operations that `./cascade ship` and `./cascade close --ship` perform, and the
`gh pr ready` that `./cascade ready` performs, for those same branches. (`pre-pr`
writes its sentinel file, not a commit, and needs no grant.) No history
rewriting, no merges: `gh pr merge` stays with humans, `--auto` included.

One iteration:

1. `./cascade status` — show the table to the user unchanged.
2. `./cascade next` — take the emitted actions **in printed order**, running one
   build at a time, never in parallel:
   - `PREP:<r>` → `./cascade prep <r>`
   - `BUILD:<r>` → `./cascade build <r>`
   - `PREPR:<r>` → run the `pre-pr` skill inside `<r>` (scope: dependency/code
     change → `./gradlew build dokkaGenerate`; the wave's clean build already
     ran), then `./cascade ship <r>`
   - `SHIP:<r>` → `./cascade ship <r>` (the PR opens as a draft)
   - `READY:<r>` → `./cascade ready <r>`: every check on `<r>`'s draft wave PR
     passed, so it marks the PR ready for review, which makes the
     organization's ruleset request the Copilot review now. Never run
     `gh pr ready` or request a review yourself. `ready` checks again: on
     exit 4 (checks running) treat it as `WAIT-REVIEW:<r>`; on exit 3 (a check
     failed) report the PR under **Needed from you** — it names no skill.
     After a successful `ready`, auto-merge comes next, and `gh pr merge` stays
     with humans: list the PR under **Needed from you** as
     `gh pr merge <url> --auto --merge`.
   - `READY:config` → `./cascade ready config`: the same for the closing
     `config` PR.
   - `FIX-PUBLISH:<r>` → `<r>`'s `publish.yml` run failed after its PR merged,
     or never started (`status` links the run, or the merge commit if none
     started). A human fixes the cause, often in `config`: list it under
     **Needed from you**.
   - `REBUMP:<r>` → the base branch published the wave's version of `<r>`
     first. A human merges the base branch into the wave branch, resolving a
     `version.gradle.kts` conflict by the `bump-version` Conflict Rule: list it
     under **Needed from you**.
   - After either fix, once the user says it is done: `./cascade refresh <r>`
     re-runs `prep` for `<r>` and exits 3 to ask for the rebuild. Take it on
     through the `BUILD` and `PREPR` that `next` prints (`PREPR` ends with
     `./cascade ship <r>`), and re-pin each downstream repo with
     `./cascade refresh <downstream>`.
   - `CLOSE` → `./cascade close`, then `pre-pr` in `config`, then
     `./cascade close --ship`. The closing PR opens as a draft too:
     `WAIT-REVIEW:config` while its checks run, then `READY:config`.
   - `DONE` → nothing to run: the closing PR is ready for review or merged.
     `DONE` is final only once that PR merges: a closing PR closed without
     merging records no vector, and `next` prints `CLOSE` again — run it as
     above.
3. On **exit 3**: run exactly the skill the message names, in the repo it
   names, then re-run the printed resume command. Never improvise past a gate.
4. On **exit 5** (throttling halt): stop all builds immediately, tell the user,
   and wait for their explicit `./cascade resume` decision. Do not retry.
5. When only `WAIT-*` actions remain (`WAIT-REVIEW:config` included), not
   counting `FIX-PUBLISH` and `REBUMP`, which wait on a human: run
   `./cascade await --timeout-min 30` **in the background** and end the turn —
   its exit re-invokes the session. On `TIMEOUT` (exit 4): post a one-line
   heartbeat and re-await; after two idle cycles, extend to `--timeout-min 60`.
   A `WAIT-REVIEW` whose status note starts with `draft, a check failed` needs
   a fix, not a wait: list it under **Needed from you**. `status` has no row
   for the closing PR, so on a `TIMEOUT` with `WAIT-REVIEW:config` left, probe
   it with `./cascade ready config` and handle the exit as under `READY:<r>`.
6. End every iteration with the status table plus a short **"Needed from you"**
   list (PRs awaiting review, the auto-merge lines of PRs marked ready this
   iteration, drafts with a failed check, failed publishes and re-bumps
   awaiting a human fix, parks awaiting decisions).

Honesty rules: never advance state by memory — only `./cascade status` output
counts; never report a repo done without its `published-remote` derivation; a
park is a report, not a failure.
