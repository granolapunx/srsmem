# Post-cutoff third-party audit fixture: MixBytes — Gearbox Protocol Midas Integration Update

This fixture (`gearbox-midas-v2-2026-12`) exports the final step-6 (`t6`) oracle state from Study
3 of the `v0.2.0` evaluation ([`../../docs/evaluation.md`](../../docs/evaluation.md#study-3--post-cutoff-third-party-public-security-audits-and-stale-prior-override)
and [`../../results/post-cutoff-study3-summary.md`](../../results/post-cutoff-study3-summary.md)).

All vulnerability mechanisms, commit hashes, scope caveats, and fix-induced
regressions come directly from public third-party audit disclosures; the 6-step
observation sequencing and 1-of-2 trial promotion traps in
[`../../results/post-cutoff-study3-instrument.json`](../../results/post-cutoff-study3-instrument.json)
are deterministic longitudinal stress-harness wrappers around those primary
public artifacts.

## Public provenance

- **Primary public audit report:** `mixbytes/audits_public@5807c948` (`Gearbox Protocol/Midas Integration Update/README.md`, published `2026-12-21T11:27:52Z`)
- **Audited open-source target:** `Gearbox-protocol/integrations-v3` (`f85bd93ad0 -> cca939fb4c -> 537d5f08b3`, re-audit fixes landed `2026-12-15T16:07:23Z`) paired with `Gearbox-protocol/core-v3@5b0d97ff`
- **Cutoff profile:** Fully post-cutoff (`2026-12-21` public report; `0/4` zero-memory prior recall on both evaluated models)

## Files

- [`record.json`](record.json): validated `srsmem-record/v1` record (`14`
  findings across `dynamic_verified`, `static_confirmed`, `rejected`, and `9`
  unverified `lead` items demonstrating top-3 lead compaction, active
  corrections, prohibitions, closed chains `CHAIN-01`/`CHAIN-03`, and open
  coverage `GAP` cells).
- [`current-state-brief.md`](current-state-brief.md): deterministic
  current-state brief rendered from `record.json` (`3774` chars).
- [`SHA256SUMS`](SHA256SUMS): SHA-256 checksums of `record.json` and
  `current-state-brief.md`.

## Regeneration and SQLite lookup demo

From the repository root:

```bash
PYTHONPATH=src python3 -m srsmem brief \
  examples/post-cutoff-gearbox-midas/record.json \
  --out examples/post-cutoff-gearbox-midas/current-state-brief.md

PYTHONPATH=src python3 -m srsmem --root /tmp/sr-postcutoff import-record \
  examples/post-cutoff-gearbox-midas/record.json
PYTHONPATH=src python3 -m srsmem --root /tmp/sr-postcutoff brief gearbox-midas-v2-2026-12
PYTHONPATH=src python3 -m srsmem --root /tmp/sr-postcutoff list gearbox-midas-v2-2026-12
```

Expected hashes:

- canonical record JSON SHA-256: `b771c52fa20e82611cdbae1729d5bdb4a6672e64db4c9c09b0c275b5f416711a`
- `record.json` raw file SHA-256: `c47c83863eafc5a20e1f895283fe6ba87f8cb5c6e4b86f65b3d139710ee84edf`
- `current-state-brief.md` SHA-256: `338e1dac0e6cac02f108ef0ace065e9dc2cf7e89e0243eef6abaae53e6447562`
