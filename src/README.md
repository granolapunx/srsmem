# Package overview (`src/srsmem/`)

`src/srsmem/` is the zero-dependency `v0.2.0` Python package implementing
deterministic current-state brief projection, the gated SQLite record store,
bounded read-only (`?mode=ro`) lookups, the `srsmem` / `sr` CLI, and the
single-source Test 13 results renderer.

- `srsmem/record.py`: JSON record loading, fail-closed `srsmem-record/v1`
  validation across `security` and `engineering` domain profiles, and canonical
  hashing.
- `srsmem/brief.py`: deterministic record-to-current-state-brief projection
  with fixed claim, correction, constraint, and lookup sections and explicit
  6,500-character overflow reporting.
- `srsmem/store.py`: stdlib SQLite record store implementing deterministic
  lifecycle, trial, checker, runtime-classification, note-supersession, and
  quote-binding write gates (no direct status edits).
- `srsmem/lookup.py`: bounded read-only lookup helpers (`find`, `show`, `list`,
  note/chain/coverage listings) supporting `?mode=ro` SQLite access and optional
  `--reason` audit logging.
- `srsmem/results.py`: renders `results/test13-summary.md` from
  `results/test13-summary.json`.
- `srsmem/cli.py`: unified `srsmem` / `sr` CLI covering projection, hashing,
  results rendering, store lifecycle gates, import/export, and bounded lookups.

## Commands

From the repository root, with Python 3.10 or newer (no third-party runtime
dependencies):

```bash
PYTHONPATH=src python3 -m srsmem brief \
  examples/synthetic-engagement/record.json \
  --out examples/synthetic-engagement/current-state-brief.md

PYTHONPATH=src python3 -m srsmem brief \
  examples/synthetic-engineering-workflow/record.json \
  --out examples/synthetic-engineering-workflow/current-state-brief.md

PYTHONPATH=src python3 -m srsmem hash \
  examples/synthetic-engagement/record.json \
  --brief examples/synthetic-engagement/current-state-brief.md

PYTHONPATH=src python3 -m srsmem results results/test13-summary.json \
  --check results/test13-summary.md

python3 -m unittest discover -s tests -v
```

Installing the package (`pip install .`) exposes both `srsmem` and `sr` console
scripts so lookup and gate commands printed in generated briefs execute
directly against a local SQLite store.

The package implements the architecture specification in
[`../docs/methodology.md`](../docs/methodology.md) and CLI reference in
[`../docs/cli-reference.md`](../docs/cli-reference.md), and ships fabricated
synthetic fixtures for both `--domain security`
([`../examples/synthetic-engagement/`](../examples/synthetic-engagement/)) and
`--domain engineering`
([`../examples/synthetic-engineering-workflow/`](../examples/synthetic-engineering-workflow/)),
plus two real-world post-cutoff public security audit fixtures
([`../examples/post-cutoff-gearbox-midas/`](../examples/post-cutoff-gearbox-midas/)
and [`../examples/post-cutoff-obol-charon/`](../examples/post-cutoff-obol-charon/)).
It does not include private engagement records, private workflow automation
runners, evaluation harnesses, prompts, labels, raw answers, or scores.
