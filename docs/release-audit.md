# Public release audit

Date: 2026-12-28 (UTC). This audit covers the single-commit `v0.2.0` release
tree for `granolapunx/srsmem`. No private engagement data or frozen research
artifacts were modified.

## Checks performed

1. **Single-commit release history.** I replaced the earlier draft history
   with one clean orphan initial commit and annotated tag `v0.2.0` authored by
   `granolapunx <284846002+granolapunx@users.noreply.github.com>`.
2. **Secret, target, and identity scan.** I scanned the complete tracked tree
   and full `git log --all -p` diff for credential/API-key patterns, personal
   names and emails, internal hostnames, private workspace paths, private
   scanner tokens, private target identifiers, advisory IDs, and internal
   benchmark harness codes. Zero matches were found.
3. **Tracked content and artifact verification.** The tracked file set contains
   only the `v0.2.0` standard-library package, documentation (including CLI and
   gate reference), fabricated synthetic `security` and `engineering` fixtures
   plus two public third-party post-cutoff audit fixtures with pinned
   `SHA256SUMS`, frozen aggregate/anonymized Test 13 results
   (`results/test13-summary.{json,md}`), sanitized Study 3 post-cutoff
   instrument and summary files (`results/post-cutoff-study3-*`), CI workflow,
   and repository metadata. All 41 unit, golden, gate, lookup, and
   documentation-link hygiene tests and the single-source Test 13 Markdown
   generation check pass.
4. **Private workspace isolation.** Private engagement records, raw prompts,
   labels, answers, judge scores, and workflow/evaluation harnesses remain
   strictly private and are never included in this repository.

## Result

The `v0.2.0` public repository history and release tree contain no private
engagement data, credentials, secrets, personal identifiers, internal hostnames,
or generated private benchmark outputs as of this audit. Re-run the full tree
and history scan before any subsequent public commit or tag.
