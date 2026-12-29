# Data and reproducibility

## Public repository

This repository contains only:

- architecture, CLI, and security threat-model documentation (`docs/`);
- the `v0.2.0` standard-library projection, gated SQLite store, bounded lookup
  layer, and unified `srsmem` / `sr` CLI in `src/srsmem/`;
- fabricated synthetic fixtures for the `security` (`examples/synthetic-engagement/`)
  and `engineering` (`examples/synthetic-engineering-workflow/`) profiles, plus
  real-world post-cutoff third-party security audit fixtures
  (`examples/post-cutoff-gearbox-midas/` and `examples/post-cutoff-obol-charon/`),
  generated briefs, and golden tests;
- frozen single-source Test 13 aggregate/anonymized results in `results/`,
  Study 3 post-cutoff instrument and summary files in
  `results/post-cutoff-study3-*`, and multi-study `v0.2.0` evaluation summaries
  in `docs/evaluation.md`;
- release metadata and contributor/security documents.

## Private artifacts

Real engagement records, findings, prompts, labels, scores, frozen briefs, and
disclosure material contain unpublished vulnerability information and remain
private. They are not published here. Frozen private artifacts are hash-pinned
and audited in the private research workspace. The public repository contains
no real engagement briefs, private findings, vulnerability details, prompts,
answers, or scores.

Both synthetic examples (`examples/synthetic-engagement/` and
`examples/synthetic-engineering-workflow/`) are fabricated and are not real
security or production records. Do not treat them as real engagement data.

## Reproducing the synthetic examples

Requirements: Python 3.10 or newer, standard library only (no third-party
runtime dependencies; see `pyproject.toml` and `requirements.txt`). Install in
editable mode (`python3 -m pip install -e .`) or run directly from the
repository root with `PYTHONPATH=src`:

```bash
PYTHONPATH=src python3 -m srsmem brief examples/synthetic-engagement/record.json \
  --out examples/synthetic-engagement/current-state-brief.md

PYTHONPATH=src python3 -m srsmem hash examples/synthetic-engagement/record.json \
  --brief examples/synthetic-engagement/current-state-brief.md

PYTHONPATH=src python3 -m srsmem brief examples/synthetic-engineering-workflow/record.json \
  --out examples/synthetic-engineering-workflow/current-state-brief.md

PYTHONPATH=src python3 -m srsmem hash examples/synthetic-engineering-workflow/record.json \
  --brief examples/synthetic-engineering-workflow/current-state-brief.md

python3 -m unittest discover -s tests -v
```

The golden tests verify the exact brief bytes, the canonical record hashes,
SQLite import/export round-trips, and the raw file hashes in both
`examples/synthetic-engagement/SHA256SUMS` and
`examples/synthetic-engineering-workflow/SHA256SUMS`.

## Reproducing the results summary

The evaluation summary Markdown is generated from one JSON source:

```bash
PYTHONPATH=src python3 -m srsmem results results/test13-summary.json \
  --out results/test13-summary.md

PYTHONPATH=src python3 -m srsmem results results/test13-summary.json \
  --check results/test13-summary.md
```

The JSON holds aggregate numerators/denominators, anonymized per-engagement
counts, Wilson intervals, paired cell differences with t and bootstrap
intervals, and per-role/arm timing and token accounting. The Markdown is
checked by `tests/test_results.py` so the two cannot drift.

## Benchmark reproducibility and boundaries

Brief rendering is deterministic with respect to record state. Before running
private trials, I froze briefs, instruments, prompts, thresholds, and SHA-256
digests. Frozen aggregate results in `results/test13-summary.{json,md}` come
from the initial Test 13 baseline (Part I of [`evaluation.md`](evaluation.md));
Part II reports the three de-confounded `v0.2.0` studies (with Study 3's full
post-cutoff public audit instrument and summary released in
`results/post-cutoff-study3-*`). Because private target records, prompts, raw
answers, and private harnesses contain confidential engagement context, public
readers can audit the shipped `v0.2.0` code, public post-cutoff fixtures, and
reported denominators directly, while private engagement runs remain withheld.

## History and release audit

Before publishing `v0.2.0`, I audited the repository tree and git history for
private engagement data, personal environment paths, and secrets: all commits
and file paths in `git log --all` were checked, and the tracked tree contains
only public package code, documentation, synthetic and public third-party audit
fixtures, benchmark summaries, and release metadata. Every future commit must
pass the same check: never include personal environment files, local notes,
secrets, model weights, raw logs, private engagement records, or unredacted
private benchmark transcripts. Audit steps and results are recorded in
[`release-audit.md`](release-audit.md).
