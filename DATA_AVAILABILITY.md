# Data availability

## Available in this repository

- Architecture and projection specification ([`docs/methodology.md`](docs/methodology.md)),
  CLI and gate reference ([`docs/cli-reference.md`](docs/cli-reference.md)), and
  security threat model ([`docs/security-threat-model.md`](docs/security-threat-model.md)).
- The `v0.2.0` standard-library projection, gated SQLite store, bounded lookup
  layer, and unified `srsmem` / `sr` CLI ([`src/srsmem/`](src/srsmem/)) with
  unit, golden, and hygiene tests ([`tests/`](tests/)).
- Fabricated synthetic fixtures for the `security`
  ([`examples/synthetic-engagement/`](examples/synthetic-engagement/)) and
  `engineering`
  ([`examples/synthetic-engineering-workflow/`](examples/synthetic-engineering-workflow/))
  domain profiles, plus two real-world post-cutoff third-party security audit
  fixtures
  ([`examples/post-cutoff-gearbox-midas/`](examples/post-cutoff-gearbox-midas/)
  and [`examples/post-cutoff-obol-charon/`](examples/post-cutoff-obol-charon/))
  derived from public MixBytes (`2026-12-21`) and Trail of Bits (`2026-12-16..21`)
  disclosures.
- Frozen aggregate and anonymized Test 13 evaluation results
  ([`results/test13-summary.json`](results/test13-summary.json) and generated
  [`results/test13-summary.md`](results/test13-summary.md)), the full Study 3
  post-cutoff evaluation instrument and results
  ([`results/post-cutoff-study3-instrument.json`](results/post-cutoff-study3-instrument.json)
  and [`results/post-cutoff-study3-summary.{json,md}`](results/post-cutoff-study3-summary.md);
  index in [`results/README.md`](results/README.md)), and anonymized summaries of
  Studies 1–2 in [`docs/evaluation.md`](docs/evaluation.md).
- Release metadata, changelog, CI workflow, and contributor/security documents.

## Withheld private data

Real engagement records, findings, vulnerability details, frozen private
briefs, prompts, labels, judge scores, raw answers, private workflow runners,
and disclosure material are not publicly released because they contain
unpublished security information and confidential engagement state. Public
readers can audit the `v0.2.0` store/projection/lookup implementation, reported
numbers, denominators, and aggregation rules, but cannot rerun the private
trials from this repository.

Both synthetic Acme examples (`acme-widget-v2.4` and
`acme-storage-migration-2026`) are fabricated and are not real security or
production records. Do not use them as real records.

## Requests and conditions

Access to private research artifacts is not granted through this repository.
Any future release of additional data would require review for confidentiality,
disclosure permission, and label validation. Questions about the public
materials can be raised in the issue tracker without including private
engagement data.
