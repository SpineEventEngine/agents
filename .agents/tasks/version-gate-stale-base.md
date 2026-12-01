---
slug: version-gate-stale-base
branch: version-gate-stale-base
owner: claude
status: in-review
started: 2026-12-01
related-memories: []
---

## Goal

`version-bumped.sh` — and through it `publish-version-gate.sh` — must not pass
an unbumped branch because a trunk ref lags: a local `master`/`main` behind
the remote one, or a branch left over from a `master` → `main` rename. With
`VERSION_BUMPED_BASE` unset, the default base is the most advanced of the trunk
refs that exist — `origin/master`, `origin/main`, `master`, `main` — skipping
any ref that is behind another. The script stays offline: it never fetches, and
falls back to the local trunk when there is no remote-tracking ref.

## Context

Seen on 2026-12-01 in a `core-jvm-compiler` app worktree. Local `master` was at
`2.0.0-SNAPSHOT.112`; `origin/master` and HEAD's merge base were at `.120`. The
script printed `OK (… .112 -> .120)` for an unbumped branch, and the gate let
`./gradlew build` republish `.120` to Maven Local over master's artifact. With
`VERSION_BUMPED_BASE=origin/master` it blocked as it should.

App worktrees and long-lived clones keep a local `master` nobody pulls — the
main checkout is often parked on another branch — while any `git fetch` keeps
`origin/master` current. The `bump-version` skill already told agents to compare
against `origin/<base>`; the script default and the hook did not.

## Plan

- [x] Resolve the default base in `version-bumped.sh`: pick the trunk name as
      before (local `master`, then local `main`), then use
      `origin/<trunk>` unless `refs/heads/<trunk>` contains it (up to date, or
      ahead with unpushed commits). With no local trunk, use `origin/master`
      or `origin/main` rather than failing. Name the base in the `OK` line.
- [x] Tests in `scripts/tests/test_hooks.py`: stale local trunk blocks (script
      and hook); up-to-date, ahead, diverged, remote-only, no-remote, `main`,
      on-base, and the `VERSION_BUMPED_BASE` override.
- [x] Docs: the script header, `skills/version-bumped/SKILL.md`, and the
      `bump-version` idempotency gate.
- [x] Run the hook suite.
- [x] Review (Codex, P1): a local `master` left over from a rename beside a
      live `origin/main` still passed. Replace name-first resolution with
      ancestry: drop every trunk ref strictly behind another, take the first
      left of `origin/master`, `origin/main`, `master`, `main`. Tests for the
      leftover local `master`, the leftover `origin/master`, and both.

## Log

- 2026-12-01 — drafted from the incident report; executing.
- 2026-12-01 — the new tests failed on the old script as the incident did
  (stale trunk: `OK (1.0.0 -> 1.0.1)`, hook exit 0; remote-only: exit 2), and
  pass with the fix. Full `scripts/tests` suite green. Awaiting review; not
  pushed.
- 2026-12-01 — PR #57 opened. Codex found the rename leftover gap (present
  before this branch too). Neither of its fixes holds: remote names first lets
  an unpruned `origin/master` win over a live `main`, and `origin/HEAD` is not
  moved by a fetch (`fetch.followRemoteHEAD` defaults to `create`). Switched to
  the ancestry rule; two of the three new tests were false passes before it. A
  level local trunk now reads as `origin/<trunk>` (same commit, same verdict).

## Follow-ups

- `skills/pre-pr/SKILL.md` step 1 defaults its base to the local `master` and
  reads `version.gradle.kts` there itself, so it can still be misled by a
  lagging local trunk. Align it with this default or have it call the script.
