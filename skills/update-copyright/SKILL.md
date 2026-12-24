---
name: update-copyright
description: >
  Updates source file copyright headers from the IntelliJ IDEA copyright
  profile, replacing `today.year` with the current year. Automatically applies
  to changed source files when source files are modified in a change set. In
  repositories that consume the shared `config` submodule, files distributed
  by `config` (such as `buildSrc/`) are skipped — their headers are owned by
  `config`, not by the consumer's copyright profile.
---

# Copyright update

**Command:** `python3 .agents/skills/update-copyright/scripts/update_copyright.py`

1. Scope:
   - Automatic follow-up after edits: collect the source files modified by the
     current change set and pass those paths explicitly. Do not run the command
     without paths in the automatic path. If no changed source files remain
     after filtering, skip the command.
   - User-provided files/dirs: pass the requested paths explicitly.
   - Repo-wide refresh: use no explicit paths only when the user directly asks
     to update all tracked source files.
2. Repo-wide refresh → run with `--dry-run` first, then without.
3. Relay stdout (notice source, file count, changed paths) to the user.
4. Never add a copyright header to a file that does not already have one.

## Third-party attribution

Files derived from an upstream project credit it ahead of the profile holder's own notice,
in one of two forms:

- on a line of its own: `Copyright 2023, The Flogger Authors.` above
  `Copyright 2026 CodeMatters, Lda.`;
- as a segment ahead of the holder's on the same line, separated by `;`:
  `Copyright 2023, The Flogger Authors; 2025, TeamDev. All rights reserved.`.

Re-stamping **keeps every such credit** verbatim and refreshes only the profile holder's
year. This keeps the upstream attribution that Apache-2.0 §4(c) requires, instead of
collapsing the header to the profile's single-holder notice. A header that carries only the
profile's own holder is stamped exactly as before. Only lines that begin with `Copyright` are
carried over: the notice replaces any other attribution in the old header.
A profile with more than one copyright line is handled the same way, line by line: an old
line that fits one of them, with a year range or upstream segments, is refreshed into it.

When no copyright line fits the profile's first line (for example, because the profile's
holder has changed since the header was stamped), the script takes the last copyright line
for the former holder's and replaces it. Segments ahead of the former holder's on that line
become a notice of their own: `Copyright 2023, The Flogger Authors; 2025, TeamDev. …`
becomes `Copyright 2023, The Flogger Authors.` above the new holder's line. The rule is
positional, so an upstream credit on the last copyright line is replaced. That happens when
the credit is the header's only copyright line, or when it sits below the former holder's;
check such files by hand.

## Files distributed by the `config` repository

The shared mechanism — what "project-owned" means, how to detect a
`config`-consuming repo, the `buildSrc/src/main/kotlin/module.gradle.kts`
exception, and the `config`/`agents` source-repo exemption — is described in
`.agents/guidelines/project-owned-files.md`. The list below is the
copyright-relevant subset the `update_copyright.py` script encodes; keep the
two in sync.

In a repository that consumes the shared `config` submodule (its `.gitmodules`
declares a submodule with `path = config`), the script skips the files that
`config`'s `migrate` script distributes into the repo: `./config/pull`
overwrites them on every pull, so their headers are owned by `config`, not by
the consumer's copyright profile. The skip applies to explicit paths (including
the automatic follow-up run after edits) and to repo-wide runs alike:

- `buildSrc/` — except `buildSrc/src/main/kotlin/module.gradle.kts`, which
  `migrate` preserves across pulls, so the consumer owns it; its
  `*-module.gradle.kts` siblings (e.g. `jvm-module.gradle.kts`) *are*
  distributed and stay skipped.
- The root files `gradle.properties`, `.codecov.yml`, and `lychee.toml`.
- `.github/workflows/<name>` when the `config` submodule carries a workflow of
  the same basename in its `.github/workflows/` or `.github-workflows/`
  directory. Repo-specific workflows — including variants that replace a
  distributed workflow via a `config:replaces` directive and so ship under a
  different basename — keep being stamped. When the submodule is not
  checked out, the comparison is impossible and all workflow files are treated
  as consumer-owned (stamped).

The `config` and `agents` source repositories declare no `config` submodule,
so the rule is inert there and their own `buildSrc/`, `gradle.properties`, etc.
keep being stamped — correct, since those files are project-owned at the
source. Do **not** skip a path merely because a same-named file exists
somewhere under the `config/` submodule: `config` carries files it does not
distribute (e.g. its own `README.md`). The set mirrors what `config`'s
`migrate` script copies; if that script changes what it distributes, update
the exclusions in `update_copyright.py` to match.
