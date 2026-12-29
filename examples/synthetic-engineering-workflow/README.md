# Synthetic engineering workflow example

This is a fabricated Acme Storage Engine v3.2 migration workflow (`domain:
"engineering"`) used to demonstrate `srsmem`'s `--domain engineering`
software-engineering profile. It contains no real production or proprietary
system data.

## Files

- [`record.json`](record.json): `srsmem-record/v1` engineering workflow fixture
  with a verified benchmark claim (`ENG-01`), an analyzed design claim
  (`ENG-02`), an unverified hypothesis (`ENG-03`), a rejected hypothesis
  (`ENG-04`), a superseded overview (`#1`) replaced by active overview `#6`, a
  cutover constraint (`#2`), a workload correction (`#3`), an open rollout chain
  (`CHAIN-02`), an automatically closed chain (`CHAIN-01`, resting on rejected
  `ENG-04`), and a `GAP` fault-injection coverage cell.
- [`current-state-brief.md`](current-state-brief.md): exact deterministic output
  of `srsmem brief` for `record.json` (rendering `## DELIVERABLES / RELEASE` and
  engineering claim labels).
- [`SHA256SUMS`](SHA256SUMS): SHA-256 checksums of `record.json` and
  `current-state-brief.md`.

## Regeneration command

From the repository root:

```bash
PYTHONPATH=src python3 -m srsmem brief \
  examples/synthetic-engineering-workflow/record.json \
  --out examples/synthetic-engineering-workflow/current-state-brief.md

PYTHONPATH=src python3 -m srsmem hash \
  examples/synthetic-engineering-workflow/record.json \
  --brief examples/synthetic-engineering-workflow/current-state-brief.md
```

Expected hashes:

- canonical record JSON SHA-256:
  `61152c5edc11954f413d0112928c2925e3a2e4fd38d8063f317df6e9c9681b99`
- `record.json` raw file SHA-256:
  `9042e446a38eaeae93171fd3378cbeca813f18c77af3e0a56db0d9e30e5deadd`
- `current-state-brief.md` SHA-256:
  `fc3a9f139aa6f73dbe57ffd8a5964b93264b948f7b87146fa177ba6783c6d1ce`

These hashes and the JSON ↔ SQLite round-trip are pinned by the test suite in
`tests/`.
