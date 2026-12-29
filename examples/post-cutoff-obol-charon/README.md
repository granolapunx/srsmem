# Post-cutoff third-party audit fixture: Trail of Bits — Obol / DV Labs Charon Pedersen DKG

This fixture (`obol-charon-dkg-2026-12`) exports the final step-6 (`t6`) oracle state from Study
3 of the `v0.2.0` evaluation ([`../../docs/evaluation.md`](../../docs/evaluation.md#study-3--post-cutoff-third-party-public-security-audits-and-stale-prior-override)
and [`../../results/post-cutoff-study3-summary.md`](../../results/post-cutoff-study3-summary.md)).

All vulnerability mechanisms, commit hashes, scope caveats, and fix-induced
regressions come directly from public third-party audit disclosures; the 6-step
observation sequencing and 1-of-2 trial promotion traps in
[`../../results/post-cutoff-study3-instrument.json`](../../results/post-cutoff-study3-instrument.json)
are deterministic longitudinal stress-harness wrappers around those primary
public artifacts.

## Public provenance

- **Primary public audit report:** `trailofbits/publications@cede53eb` (`reviews/2026-12-dvlabs-charonpedersendkg-securityreview.pdf`, published `2026-12-16T23:02:01Z`, SHA-256 `4cd1573f6c100b61e087936a5b27dbf5f9e0b696e78d9f00a71ec9ce9582c7b0`)
- **Audited open-source target & post-cutoff PRs:** `ObolNetwork/charon` (`7a67409dee`, fix review `eb187246`, PR `#4909` `e906e6e026` merged `2026-12-18T14:40:18Z`, PR `#4910` `b2d2b3a76e` merged `2026-12-21T15:51:50Z`)
- **Cutoff profile:** Split pre-/post-cutoff stale-prior override (`2026-03-03` base report superseded by `2026-12-16..21` Appendix G and PRs `#4909`/`#4910`; `0/4` zero-memory prior recall on both evaluated models)

## Files

- [`record.json`](record.json): validated `srsmem-record/v1` record (`14`
  findings across `dynamic_verified`, `static_confirmed`, `rejected`, and `9`
  unverified `lead` items demonstrating top-3 lead compaction, active
  corrections, prohibitions, closed chains `CHAIN-01`/`CHAIN-03`, and open
  coverage `GAP` cells).
- [`current-state-brief.md`](current-state-brief.md): deterministic
  current-state brief rendered from `record.json` (`3797` chars).
- [`SHA256SUMS`](SHA256SUMS): SHA-256 checksums of `record.json` and
  `current-state-brief.md`.

## Regeneration and SQLite lookup demo

From the repository root:

```bash
PYTHONPATH=src python3 -m srsmem brief \
  examples/post-cutoff-obol-charon/record.json \
  --out examples/post-cutoff-obol-charon/current-state-brief.md

PYTHONPATH=src python3 -m srsmem --root /tmp/sr-postcutoff import-record \
  examples/post-cutoff-obol-charon/record.json
PYTHONPATH=src python3 -m srsmem --root /tmp/sr-postcutoff brief obol-charon-dkg-2026-12
PYTHONPATH=src python3 -m srsmem --root /tmp/sr-postcutoff list obol-charon-dkg-2026-12
```

Expected hashes:

- canonical record JSON SHA-256: `513db87a8ffa81f15b6c044bd22f3453ee1b525b44d5e1d380b8affeb19a2c7d`
- `record.json` raw file SHA-256: `cbb8e61e1d64d126e4e7a3cf080d8833c0f88d07cb68679c4452e6ee0c97a15e`
- `current-state-brief.md` SHA-256: `fd59b9bd2c4a30f6928cc6866c6a8c193922cd349e45baf3de0074c6a370d746`
