# 📝 Quick Reference Card

🚫 **Do not write to git history**
(commit/push/tag/rebase/merge/cherry-pick/reset/`gh pr merge`) without
explicit authorization. See
[`safety-rules.md`](safety-rules.md) → *Commits and history-writing*.
Authorization comes only from a skill's `## Commit authorization`
section, the user's current prompt, or an unrevoked session grant —
never from `CLAUDE.md` or memory.

🔑 **Never commit secrets** (private keys, service-account JSON, tokens).
Decrypted `*.gpg` twins like `spine-dev.json` must stay gitignored; stage
explicit paths, not `git add -A`. The `secret-scan` hook is a backstop, not
permission. See [`safety-rules.md`](safety-rules.md) → *Secrets and credentials*.

At session start, read `max-line-length` from `coding.md` frontmatter and
wrap new lines under it. See `coding.md § Line length`.

🔎 **Search files with `rg`, and always pass a path**: `rg pattern .`.
Without a path, `rg` may search stdin, and hang or find nothing. Add
`--hidden` to include `.agents`, `.github`, and `.claude`. Use `git grep`
only for a revision that is not checked out, such as `origin/master` of a
sibling repo. For word boundaries there, use `-P` or `-w`, not `-E`: on
macOS, `git grep -E` silently matches nothing for `\b`. Before trusting an
empty result, run the pattern on something known to match.
