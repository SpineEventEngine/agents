---
description: >
  Bump the project version in version.gradle.kts per Spine SDK versioning
  policy.
argument-hint: "[snapshot|minor|major]"
allowed-tools: >-
  Read, Edit, Bash(git status:*), Bash(git diff:*), Bash(git log:*),
  Bash(git fetch:*), Bash(git merge-base:*), Bash(./gradlew:*)
model: haiku
---

Follow the `bump-version` skill exactly:

- Skill: `.agents/skills/bump-version/SKILL.md`
- Read the skill first; it owns the policy (snapshot numbering, version
  conflicts, rebuilding reports).
- Increment requested by the user: $ARGUMENTS (treat as "snapshot" if empty).
- Inspect `git status --short` before editing; preserve unrelated user changes.
- Commit as the skill's `## Commit authorization` section allows, and nothing
  beyond it.
