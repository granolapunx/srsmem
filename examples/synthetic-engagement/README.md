# Synthetic engagement example

This is a fabricated Acme Widget v2.4 engagement used only to demonstrate the
current-state brief layout. It contains no real vulnerability or engagement
data. Do not use it as a security record.

## Files

- [`record.json`](record.json): minimal `srsmem-record/v1` source fixture. It
  includes a superseded overview note (#1), the current overview (#6), a
  constraint (#2), a correction (#3), a rejected finding (ACME-02), and a
  static-confirmed finding (ACME-01).
- [`current-state-brief.md`](current-state-brief.md): exact deterministic output
  of the public projection for `record.json`.
- [`SHA256SUMS`](SHA256SUMS): SHA-256 of the two raw files above.

## Regeneration command

From the repository root:

```bash
PYTHONPATH=src python3 -m srsmem brief \
  examples/synthetic-engagement/record.json \
  --out examples/synthetic-engagement/current-state-brief.md

PYTHONPATH=src python3 -m srsmem hash \
  examples/synthetic-engagement/record.json \
  --brief examples/synthetic-engagement/current-state-brief.md
```

Expected hashes:

- canonical record JSON SHA-256:
  `c636640e41a5b23ccc9abcfa46b00345e429a40245a04b98f79064809efccd45`
- `record.json` raw file SHA-256:
  `e937cf1677a399b5fe371f760590a136d54c025150635a661cef443891d5916b`
- `current-state-brief.md` SHA-256:
  `ea01900da79a0c0e73f001cb85be23241d617b4c5d4dd92d7821557b36757bf9`

`tests/test_brief.py` pins these values as a golden test.

## Consistency fixes in this example

The public artifact is named **current-state brief** (the old prototype header
said "Vital brief"). The projection states `Verified findings: none recorded.`
and separately labels `Static-confirmed findings (not dynamically verified):`
so ACME-01 is not contradicted by a "no verified findings" line. The coverage
lookup uses the actual slug, and the gate includes the data-not-instructions
rule. The fixture and golden output are regenerated together.
